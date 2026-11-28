#!/usr/bin/env python3
"""Submit, resume and download asynchronous JSON image-reference video jobs."""

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class AdapterError(RuntimeError):
    """An interface, configuration, or result error safe to report locally."""


def https_url(value):
    if not isinstance(value, str) or any(c.isspace() for c in value):
        raise AdapterError("Expected an HTTPS URL")
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
    ):
        raise AdapterError("Expected an HTTPS URL without credentials or a fragment")
    return parsed


def origin(value):
    parsed = https_url(value)
    return parsed.hostname, parsed.port or 443


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise AdapterError("Provider API redirected; use the final endpoint in the config")


class HTTPSDownloadRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        https_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_path(value, path, label):
    if not isinstance(path, list) or not path:
        raise AdapterError(f"{label} must be a non-empty JSON path array")
    try:
        for element in path:
            if isinstance(value, dict) and isinstance(element, str):
                value = value[element]
            elif isinstance(value, list) and type(element) is int and element >= 0:
                value = value[element]
            else:
                raise TypeError
    except (KeyError, IndexError, TypeError):
        raise AdapterError(f"The provider response does not match {label}") from None
    return value


def render(template, values, used):
    if isinstance(template, list):
        return [render(item, values, used) for item in template]
    if isinstance(template, dict):
        if set(template) == {"$input"}:
            name = template["$input"]
            if not isinstance(name, str) or name not in values:
                raise AdapterError("Unknown $input in the request template")
            used.add(name)
            return values[name]
        return {key: render(value, values, used) for key, value in template.items()}
    return template


def redacted(value):
    if isinstance(value, list):
        return [redacted(item) for item in value]
    if isinstance(value, dict):
        return {key: redacted(item) for key, item in value.items()}
    if isinstance(value, str) and value.startswith("https://"):
        parsed = urlsplit(value)
        # A provider may issue a signed URL with its token in the path or query.
        return f"https://{parsed.netloc}/[path omitted]"
    return value


def status_group(config, field):
    values = config[field]
    if not isinstance(values, list) or not values or any(not isinstance(v, str) or not v for v in values):
        raise AdapterError(f"poll.{field} must contain one or more status strings")
    return {value.casefold() for value in values}


def accepted_response(payload, step):
    if "ok_path" in step and read_path(payload, step["ok_path"], "ok_path") != step["ok_value"]:
        raise AdapterError("Provider returned an unsuccessful response code; inspect its task log")
    return payload


class VideoAPI:
    def __init__(self, config, timeout, interval):
        self.auth = config["auth"]
        self.submit = config["submit"]
        self.poll = config["poll"]
        self.duration_range = config.get("duration_range")
        if timeout <= 0 or interval <= 0:
            raise AdapterError("Timeout and polling interval must be positive")
        self.timeout = timeout
        self.interval = interval
        poll_url = self.poll["url"]
        if poll_url.count("{id}") != 1:
            raise AdapterError("poll.url must contain {id} exactly once")
        if origin(self.submit["url"]) != origin(poll_url.replace("{id}", "validation")):
            raise AdapterError("Submit and poll must use the same HTTPS origin")
        self.success = status_group(self.poll, "success")
        self.pending = status_group(self.poll, "pending")
        self.failure = status_group(self.poll, "failure")
        if self.success & self.pending or self.success & self.failure or self.pending & self.failure:
            raise AdapterError("Polling state groups must not overlap")
        self.api_opener = build_opener(NoRedirect())
        self.download_opener = build_opener(HTTPSDownloadRedirect())

    def request_payload(self, args):
        if args.duration <= 0:
            raise AdapterError("Duration must be positive")
        if self.duration_range is not None:
            minimum, maximum = self.duration_range
            if not minimum <= args.duration <= maximum:
                raise AdapterError(f"This profile supports durations from {minimum} to {maximum} seconds")
        prompt = args.prompt_file.read_text(encoding="utf-8-sig").strip()
        if not prompt:
            raise AdapterError("The prompt file is empty")
        for source in args.image_url:
            https_url(source)
        item_template = self.submit.get("reference_item", {"$input": "reference_url"})
        used = set()
        references = [render(item_template, {"reference_url": url}, used) for url in args.image_url]
        if "reference_url" not in used:
            raise AdapterError("reference_item must include reference_url")
        fields = {
            "model": args.model,
            "prompt": prompt,
            "references": references,
            "duration": args.duration,
            "ratio": args.ratio,
            "resolution": args.resolution,
        }
        used = set()
        prefix = render(self.submit.get("reference_prefix", []), fields, used)
        if not isinstance(prefix, list):
            raise AdapterError("submit.reference_prefix must be an array")
        fields["references"] = prefix + references
        body = render(self.submit["body"], fields, used)
        if not isinstance(body, dict) or not {"model", "prompt", "references"} <= used:
            raise AdapterError("submit.body must be an object that includes model, prompt and references")
        return body

    def headers(self):
        env = self.auth["env"]
        secret = os.environ.get(env)
        if not secret or any(c in secret for c in "\r\n"):
            raise AdapterError(f"Set a valid credential in the {env} environment variable")
        name = self.auth.get("header", "Authorization")
        prefix = self.auth.get("prefix", "Bearer ")
        if not isinstance(name, str) or not name or not name.replace("-", "").isalnum():
            raise AdapterError("auth.header must be an HTTP header name")
        if not isinstance(prefix, str) or any(c in prefix for c in "\r\n"):
            raise AdapterError("auth.prefix must be one string without newlines")
        return {name: prefix + secret, "Accept": "application/json"}

    @staticmethod
    def remaining(deadline):
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise AdapterError("Timed out; resume with the printed task ID once available")
        return seconds

    def request_json(self, url, headers, deadline, payload=None):
        method = "GET" if payload is None else "POST"
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
        if data is not None:
            headers = {**headers, "Content-Type": "application/json; charset=utf-8"}
        request = Request(url, method=method, headers=headers, data=data)
        boundary = 2 * 1024 * 1024
        try:
            with self.api_opener.open(request, timeout=min(30, self.remaining(deadline))) as reply:
                raw = reply.read(boundary + 1)
        except HTTPError as exc:
            raise AdapterError(f"The provider returned HTTP {exc.code} for {method}") from None
        except (URLError, TimeoutError, OSError):
            raise AdapterError(f"The provider API connection failed during {method}") from None
        if len(raw) > boundary:
            raise AdapterError("Provider JSON exceeds the 2 MiB response limit")
        try:
            return json.loads(raw)
        except (ValueError, UnicodeError):
            raise AdapterError("The provider response was not valid JSON") from None

    def submit_task(self, body, headers, deadline):
        data = accepted_response(self.request_json(self.submit["url"], headers, deadline, body), self.submit)
        job = read_path(data, self.submit["id_path"], "submit.id_path")
        if not isinstance(job, (str, int)) or isinstance(job, bool) or not str(job).strip():
            raise AdapterError("The provider did not return a usable task ID")
        return str(job)

    def wait_for_video(self, job, headers, deadline):
        url = self.poll["url"].replace("{id}", quote(job, safe=""))
        while True:
            data = accepted_response(self.request_json(url, headers, deadline), self.poll)
            status = read_path(data, self.poll["status_path"], "poll.status_path")
            if not isinstance(status, str):
                raise AdapterError("Provider returned a non-text task status")
            state = status.casefold()
            if state in self.success:
                if "result_json_path" in self.poll:
                    encoded = read_path(data, self.poll["result_json_path"], "poll.result_json_path")
                    if not isinstance(encoded, str):
                        raise AdapterError("Provider returned a non-text result JSON field")
                    try:
                        data = json.loads(encoded)
                    except ValueError:
                        raise AdapterError("Provider returned invalid result JSON") from None
                link = read_path(data, self.poll["video_path"], "poll.video_path")
                https_url(link)
                return link
            if state in self.failure:
                raise AdapterError("The provider reported an unsuccessful task; inspect its task log")
            if state not in self.pending:
                raise AdapterError("Unknown task status; inspect the provider document or task log")
            time.sleep(min(self.interval, self.remaining(deadline)))

    def download(self, url, output, deadline):
        request = Request(url, headers={"Accept": "video/mp4, application/octet-stream"})
        if self.poll.get("download_auth", False):
            if origin(url) != origin(self.submit["url"]):
                raise AdapterError("An authenticated download must use the provider API origin")
            header = self.auth.get("header", "Authorization")
            # Redirects can hand off to a signed CDN URL, which must never receive the API key.
            request.add_unredirected_header(header, self.headers()[header])
        with tempfile.TemporaryFile() as temp:
            try:
                with self.download_opener.open(request, timeout=min(30, self.remaining(deadline))) as reply:
                    prefix = reply.read(12)
                    if len(prefix) < 12 or prefix[4:8] != b"ftyp":
                        raise AdapterError("The result URL did not return an MP4 video")
                    temp.write(prefix)
                    while True:
                        self.remaining(deadline)
                        part = reply.read(256 * 1024)
                        if not part:
                            break
                        temp.write(part)
            except HTTPError as exc:
                raise AdapterError(f"Result download returned HTTP {exc.code}") from None
            except (URLError, TimeoutError, OSError):
                raise AdapterError("The result download connection failed; resume to retry") from None
            temp.seek(0)
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("xb") as destination:
                try:
                    shutil.copyfileobj(temp, destination)
                except OSError:
                    destination.close()
                    output.unlink()
                    raise


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=900, help="Total seconds allowed for a job")
    parser.add_argument("--interval", type=int, default=10, help="Poll every N seconds")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("preview", "run"):
        command = commands.add_parser(name)
        command.add_argument("--model", required=True)
        command.add_argument("--prompt-file", type=Path, required=True)
        command.add_argument("--image-url", action="append", required=True)
        command.add_argument("--duration", type=int, default=17)
        command.add_argument("--ratio", default="16:9")
        command.add_argument("--resolution", default="1080p")
        if name == "run":
            command.add_argument("--output", type=Path, required=True)
    resume = commands.add_parser("resume")
    resume.add_argument("--task-id", required=True)
    resume.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main():
    args = arguments()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8-sig"))
        api = VideoAPI(config, args.timeout, args.interval)
        if args.command == "preview":
            print(json.dumps(redacted(api.request_payload(args)), ensure_ascii=False, indent=2))
            return 0
        if args.output.suffix.lower() != ".mp4" or args.output.exists() or args.output.is_symlink():
            raise AdapterError("Choose a new .mp4 output path")
        headers = api.headers()
        deadline = time.monotonic() + api.timeout
        if args.command == "run":
            job = api.submit_task(api.request_payload(args), headers, deadline)
        else:
            job = args.task_id
        print(f"Task ID: {job!r}", file=sys.stderr, flush=True)
        asset_url = api.wait_for_video(job, headers, deadline)
        api.download(asset_url, args.output, deadline)
        print(args.output.resolve())
    except AdapterError as exc:
        print(f"Video API: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print("Video API: invalid config or local file operation failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
