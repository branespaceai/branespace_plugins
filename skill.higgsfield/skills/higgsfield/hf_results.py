"""save and attach of the Branespace higgsfield skill, 0.1.0: the results folder and the
turn's outputs folder.

hf_rest.py loads this module by its explicit path after hf_store.py, with STORE set to that
module before it runs, as PROGRAM is set on hf_rest.py, and runs save and attach here with its
own namespace as rest. Beside hf_store.py it is the only code of the skill that opens, writes,
links or deletes a file: results/<receipt>/ under the state root with its part files, and one
copy of a saved image into the turn's outputs folder, with hf_store.py's private-object checks
and durable writes. POSIX only: save and attach never run on Windows. Standard library only,
Python 3.9 or later.
"""

import hashlib
import os
import stat

STORE = globals().get("STORE")
VERSION, OUTPUTS_MAX_FILES, OUTPUTS_MAX_BYTES, READ_CHUNK = "0.1.0", 4, 2097152, 65536


def results_folder(state, receipt, create):
    """The receipt's results folder, made 0700 when create is given; result_missing when it is
    absent and not made, results_unsafe when it is not private."""
    try:
        if create and not STORE.exists(state.folder, "results"):
            STORE.mkdir(state.folder, "results")
        results = STORE.directory("results", "result_missing", "results_unsafe", state.folder)
        try:
            if create and not STORE.exists(results, receipt):
                STORE.mkdir(results, receipt)
            return STORE.directory(receipt, "result_missing", "results_unsafe", results)
        finally:
            STORE.close(results)
    except OSError:
        raise STORE.Refused("results_unsafe") from None


def _part(number):
    return ".output-" + str(number) + ".part"


def write_part(folder, number):
    """A new part file for one output, 0600, never following a link; returns its descriptor."""
    try:
        return STORE.open_file(folder, _part(number), os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except OSError:
        raise STORE.Refused("results_unsafe") from None


def part_writer(descriptor):
    return lambda chunk: STORE.write_all(descriptor, chunk)


def finish_part(descriptor):
    STORE.flush(descriptor)
    os.close(descriptor)


def drop_part(folder, number):
    STORE.quiet_unlink(folder, _part(number))


def link_part(folder, number, final):
    """Give the recorded part its final name: os.link never overwrites; then drop the part."""
    try:
        os.link(_part(number), final, src_dir_fd=folder, dst_dir_fd=folder)
    except OSError:
        raise STORE.Refused("results_unsafe") from None
    STORE.remove(folder, _part(number))
    STORE.flush(folder)


def load_result(folder, name, keep):
    """(bytes, sha256, data or None) of one saved file, streamed; data only up to keep bytes."""
    try:
        descriptor = STORE.open_file(folder, name, os.O_RDONLY | os.O_NONBLOCK)
    except FileNotFoundError:
        raise STORE.Refused("result_missing") from None
    except OSError:
        raise STORE.Refused("results_unsafe") from None
    digest, size, chunks = hashlib.sha256(), 0, []
    try:
        if not STORE.private(os.fstat(descriptor), stat.S_ISREG):
            raise STORE.Refused("results_unsafe")
        chunk = os.read(descriptor, READ_CHUNK)
        while chunk:
            digest.update(chunk)
            size += len(chunk)
            chunks += [chunk] if size <= keep else []
            chunk = os.read(descriptor, READ_CHUNK)
    except OSError:
        raise STORE.Refused("results_unsafe") from None
    finally:
        os.close(descriptor)
    return size, digest.hexdigest(), b"".join(chunks) if size <= keep else None


def _outputs(folder, name, size):
    """Core's rules for the outputs folder: the user's own, 0700, at most 4 regular files with
    one link each and 2 MiB in all, the name not taken."""
    info, names, total = os.fstat(folder), os.listdir(folder), size
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise STORE.Refused("outputs_unavailable", reason="unsafe")
    if stat.S_IMODE(info.st_mode) != 0o700:
        raise STORE.Refused("outputs_unavailable", reason="unsafe")
    for entry in names:
        found = os.stat(entry, dir_fd=folder, follow_symlinks=False)
        if not stat.S_ISREG(found.st_mode) or found.st_nlink != 1:
            raise STORE.Refused("outputs_unavailable", reason="unsafe")
        total += found.st_size
    if name in names:
        raise STORE.Refused("output_exists")
    if len(names) >= OUTPUTS_MAX_FILES:
        raise STORE.Refused("outputs_unavailable", reason="count")
    if total > OUTPUTS_MAX_BYTES:
        raise STORE.Refused("outputs_unavailable", reason="size")


def copy_output(path, name, data):
    """Copy one image into the outputs folder, never a link: O_EXCL, 0600, flushed."""
    try:
        folder = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        raise STORE.Refused("outputs_unavailable", reason="unsafe") from None
    try:
        _outputs(folder, name, len(data))
        STORE.create(folder, name, data)
        STORE.flush(folder)
    except OSError:
        raise STORE.Refused("outputs_unavailable", reason="unsafe") from None
    finally:
        STORE.close(folder)


def _stem(number, kind):
    return "image-" + str(number) if kind == "image" else "video"


def _verified(receipt, folder):
    """The results entries whose file exists and is the recorded one; a missing file may be
    saved again, any other difference is results_unsafe."""
    found = []
    for entry in receipt["results"] if folder is not None else ():
        try:
            size, digest, _ = load_result(folder, entry["file"], 0)
        except STORE.Refused as refused:
            if refused.code != "result_missing":
                raise
            continue
        if (size, digest) != (entry["bytes"], entry["sha256"]):
            raise STORE.Refused("results_unsafe")
        found.append(entry)
    return found


def _download(ctx, receipt, folder, number, url, hops, rest):
    """One output into its part, then its record, then its final name (8.3 step 6)."""
    kind, kept, found, digest = receipt["kind"], bytearray(), {}, hashlib.sha256()
    descriptor = write_part(folder, number)
    writer = part_writer(descriptor)

    def sink(chunk):
        kept.extend(chunk[: max(0, rest.MODEL.JPEG_SCAN - len(kept))])
        digest.update(chunk)
        writer(chunk)

    def sniff(head, declared):
        found["media"] = rest.MODEL.media(head, declared, kind)

    left = lambda: ctx.deadline - ctx.clock()  # noqa: E731
    try:
        size = rest.WIRE.fetch(url, kind, left, sink, sniff, ctx.resolver, ctx.download, hops)
        finish_part(descriptor)
    except BaseException:
        STORE.close(descriptor)
        drop_part(folder, number)
        raise
    found_type, extension, width, height = found["media"]
    if found_type == "image/jpeg":
        width, height = rest.MODEL.jpeg_size(bytes(kept))
    entry = {"file": _stem(number, kind) + "." + extension, "bytes": size, "type": found_type}
    entry.update(sha256=digest.hexdigest(), width=width, height=height)
    receipt = STORE.record_result(ctx.state, receipt, entry, folder, ctx.now())
    link_part(folder, number, entry["file"])
    ctx.receipt = (receipt["receipt"], receipt["state"])
    return receipt


def _folder(ctx, receipt, create):
    try:
        return results_folder(ctx.state, receipt["receipt"], create)
    except STORE.Refused as refused:
        if refused.code != "result_missing":
            raise
        return None


def save(ctx, options, rest):
    """8.3: every output of a completed request into results/<receipt>/, never overwritten."""
    rest.read_key(ctx)
    rest.open_root(ctx, True)
    rest.check_marker(ctx)
    receipt = rest.find_receipt(ctx, options["receipt"])
    rest.submitted(receipt)
    folder, hops, downloaded = _folder(ctx, receipt, False), [], 0
    try:
        saved = _verified(receipt, folder)
        if not (receipt["outputs"] and len(saved) == receipt["outputs"]):
            status, _, urls = rest.read_status(ctx, receipt)
            receipt = rest.update_status(ctx, receipt, status, urls)
            if status != "completed":
                raise rest.Failure("not_completed", status=status)
            if not urls:
                raise rest.Failure("no_outputs")
            STORE.close(folder)
            folder = _folder(ctx, receipt, True)
            stems = {entry["file"].split(".", 1)[0] for entry in _verified(receipt, folder)}
            for number, url in enumerate(urls, 1):
                if _stem(number, receipt["kind"]) not in stems:
                    receipt = _download(ctx, receipt, folder, number, url, hops, rest)
                    downloaded += 1
            saved = _verified(receipt, folder)
    finally:
        for host, status in hops:
            call = {"endpoint": "GET download", "host": host, "status": status, "prompt": None}
            ctx.calls.append(call)
        STORE.close(folder)
    files = [dict(e, attachable=rest.MODEL.attachable(e)[0]) for e in saved]
    files = [dict(e, reason=rest.MODEL.attachable(e)[1]) for e in files]
    hosts = []
    for host, _ in hops:
        hosts += [] if host in hosts else [host]
    path = os.path.join(rest.root_path(ctx), "results", receipt["receipt"])
    data = {"receipt": receipt["receipt"], "request_id": receipt["request_id"]}
    data.update(folder=STORE.shown(path, ctx.home), files=files, downloaded=downloaded)
    data.update(download={"hosts": hosts, "redirects": len(hops) - downloaded})
    return rest.ok(ctx, dict(data, notice=rest.MODEL.SAVE_NOTICE), untrusted=bool(hosts))


def attach(ctx, options, values, rest):
    """9.2: a copy of one saved image into the turn's outputs folder, within Core's caps."""
    rest.turn(ctx)
    if options["send-image-to"] != rest.SEND_IMAGE:
        raise rest.Failure("acknowledgement_mismatch", option="send-image-to")
    if rest.open_root(ctx, False) is None:
        raise rest.Failure("unknown_receipt")
    receipt, number = rest.find_receipt(ctx, options["receipt"]), values["image"]
    if receipt["kind"] != "image":
        raise rest.Failure("wrong_kind")
    stem = _stem(number, "image")
    entries = [e for e in receipt["results"] if e["file"].split(".", 1)[0] == stem]
    if not entries:
        raise rest.Failure("not_saved")
    entry, folder = entries[0], results_folder(ctx.state, receipt["receipt"], False)
    try:
        size, digest, data = load_result(folder, entry["file"], rest.MODEL.ATTACH_MAX_BYTES)
    finally:
        STORE.close(folder)
    if (size, digest) != (entry["bytes"], entry["sha256"]):
        raise rest.Failure("result_missing")
    fits, reason = rest.MODEL.attachable(entry)
    if not fits:
        raise rest.Failure("not_attachable", reason=reason)
    extension = entry["file"].rsplit(".", 1)[1]
    name = "higgsfield-" + receipt["receipt"] + "-" + str(number) + "." + extension
    outputs = os.path.join(os.path.dirname(os.path.realpath(ctx.cwd)), "outputs")
    copy_output(outputs, name, data)
    shown = {"attached": name, "bytes": size, "sha256": digest, "type": entry["type"]}
    shown.update(width=entry["width"], height=entry["height"], notice=rest.MODEL.ATTACH_NOTICE)
    return rest.ok(ctx, shown)


if __name__ == "__main__":
    raise SystemExit(2)
