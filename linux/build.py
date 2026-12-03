"""Build a separate HTC U11 RAM-only console image with a cancellable 900-second reboot."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import stat
import struct
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
TWRP = "twrp-3.7.0_9-0-ocn.img"
ALPINE = "alpine-minirootfs-3.22.8-aarch64.tar.gz"
INPUT_HASHES = {
    TWRP: "a0f27f9ea8a406be700dfce723393902cb14a480c5d38985cd98e0a826baebc3",
    ALPINE: "36091efacd083c1cf5a8c837272530bff4fc72db1fbfdef559f52de0d890bca4",
}
REBOOT_SECONDS = 900
TIMER_MARKER = b"# U11 four-minute diagnostic reboot"


def restore_timer(init):
    """Keep the existing startup code; insert a background reboot after #!."""
    if b"\r" in init:
        raise ValueError("init-console must use Unix LF line endings")
    first, sep, rest = init.partition(b"\n")
    if not sep or first not in (b"#!/bin/sh", b"#!/bin/busybox sh"):
        raise ValueError("Expected init-console to start with #!/bin/sh or #!/bin/busybox sh")
    if TIMER_MARKER in init:
        raise ValueError("The four-minute timer is already present in this init")
    # Absolute applet paths work even before the original init sets PATH.
    # Background execution does not block the original startup or USB shell.
    timer = (
        TIMER_MARKER + b"\n"
        b"(\n"
        + f"    /bin/busybox sleep {REBOOT_SECONDS} &&\n".encode()
        + b"    [ ! -e /tmp/keep-running ] &&\n"
        + b"    /bin/busybox reboot -f\n"
        b") </dev/null >/dev/null 2>&1 &\n\n"
    )
    return first + sep + timer + rest


def read_input(name):
    data = (HERE / "inputs" / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != INPUT_HASHES[name]:
        raise ValueError(f"Unexpected SHA-256 for {name}")
    return data


def compress(data, level):
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output, mode="wb", compresslevel=level, mtime=0) as stream:
        stream.write(data)
    return output.getvalue()


def make_ramdisk(alpine, init):
    archive = bytearray()
    inode = 0

    def entry(name, mode, data=b"", device=(0, 0)):
        nonlocal inode
        inode += 1
        filename = name.encode() + b"\0"
        fields = (inode, mode, 0, 0, 1, 0, len(data), 0, 0, *device, len(filename), 0)
        archive.extend(b"070701" + "".join(f"{field:08x}" for field in fields).encode())
        archive.extend(filename)
        archive.extend(bytes(-len(archive) % 4))
        archive.extend(data)
        archive.extend(bytes(-len(archive) % 4))

    for name in ("bin", "lib", "proc", "sys", "config", "dev", "tmp"):
        entry(name, stat.S_IFDIR | 0o755)
    for name, device in (("console", (5, 1)), ("null", (1, 3)), ("zero", (1, 5))):
        entry("dev/" + name, stat.S_IFCHR | 0o600, device=device)
    with tarfile.open(fileobj=io.BytesIO(alpine), mode="r:gz") as source:
        for name in ("bin/busybox", "lib/ld-musl-aarch64.so.1"):
            entry(name, stat.S_IFREG | 0o755, source.extractfile("./" + name).read())
    entry("lib/libc.musl-aarch64.so.1", stat.S_IFLNK | 0o777, b"ld-musl-aarch64.so.1")
    for name in "sh cat ls ps uname reboot grep awk free uptime dmesg sleep mount".split():
        entry("bin/" + name, stat.S_IFLNK | 0o777, b"busybox")
    entry("init", stat.S_IFREG | 0o755, init)
    entry("TRAILER!!!", 0)
    return compress(archive, 9)


def make_image(init):
    recovery = read_input(TWRP)
    kernel_size = struct.unpack_from("<I", recovery, 8)[0]
    page_size = struct.unpack_from("<I", recovery, 36)[0]
    header = bytearray(recovery[:page_size])
    kernel = recovery[page_size:page_size + kernel_size]
    # In the verified Team Win image the flattened device trees follow the LZ4 frame.
    split = kernel.index(bytes.fromhex("d00dfeed"))
    raw = subprocess.run(["lz4", "-dq", "-c"], input=kernel[:split],
                         stdout=subprocess.PIPE, check=True).stdout
    switch = b"\0skip_initramfs\0"
    if raw.count(switch) != 1:
        raise ValueError("Unexpected ramdisk option in the U11 kernel")
    raw = raw.replace(switch, b"\0skip_labramfs_\0")
    kernel = compress(raw, 5) + kernel[split:]
    ramdisk = make_ramdisk(read_input(ALPINE), init)
    struct.pack_into("<I", header, 8, len(kernel))
    struct.pack_into("<I", header, 16, len(ramdisk))
    digest = hashlib.sha1()
    for section in (kernel, ramdisk, b"", b""):
        digest.update(section)
        digest.update(struct.pack("<I", len(section)))
    header[576:596] = digest.digest()
    return header + kernel + bytes(-len(kernel) % page_size) + ramdisk + bytes(-len(ramdisk) % page_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", type=Path, default=HERE / "init-console",
                        help="current startup script (without a reboot timer)")
    parser.add_argument("--output", type=Path, default=HERE / "u11-linux-console.img",
                        help="new image path; existing files are never overwritten")
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")
    init = restore_timer(args.init.read_bytes())
    image = make_image(init)
    checksum = hashlib.sha256(image).hexdigest()
    with args.output.open("xb") as stream:
        stream.write(image)
    print(f"{checksum}  {args.output}")
    print(f"Automatic reboot: {REBOOT_SECONDS} seconds after /init starts, unless /tmp/keep-running exists")
