"""Build the selected Android NDK on a matching GitHub-hosted runner."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tarfile

# Each sr-tream commit pins its own upstream LLVM submodule.
SR = {
    14: "6ec2baf92909d1dd0db1aa71553380b25d4fe9a7",
    15: "1a85155ab8c1ef3c4acfb1e673ef57bb12b6359c",
    16: "b28556d2a985e2bdcbef4bed0ecbe3b7511b3d42",
    17: "34095775617833ee507dae7fa3dffe538d33bcbf",
    18: "c0a9bfdbfd2e1011409293f19707943375829187",
    22: "588e52f9f4e2277bd68794a84fbc34f243dd61c3",
}
OBORO = "97ff5f5f038335c84da49cf14a51a865de6fe5b8"
WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
EXE = ".exe" if WINDOWS else ""


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def select_source(major, choice):
    if major in SR and choice in ("Auto", "sr-tream"):
        return "sr-tream", SR[major]
    if major == 21 and choice in ("Auto", "Oboro"):
        return "Oboro", OBORO
    raise SystemExit(f"::error::{choice} has no configured source for LLVM {major}. "
                     "Use sr-tream for 14–18 or 22, Oboro for 21.")


def install_ndk(version, host):
    if host == "linux-arm64":
        if version != "31.0.16996043":
            raise SystemExit("::error::Linux ARM64 requires the experimental r31 Beta 1 package (31.0.16996043).")
        url = "https://dl.google.com/android/repository/android-ndk-r31-beta1-linux-arm64.zip"
        run("curl", "-fSL", "--retry", "4", url, "-o", "ndk.zip")
        if output("sha1sum", "ndk.zip").split()[0] != "be1d2d5505fcee614bb81e43b77abf06b8751be3":
            raise SystemExit("NDK download failed Google's checksum check")
        run("unzip", "-q", "ndk.zip")
        Path("ndk.zip").unlink()
        return next(Path.cwd().glob("android-ndk-*/source.properties")).parent

    sdk = Path(os.environ["ANDROID_HOME"])
    ndk = sdk / "ndk" / version
    if not (ndk / "source.properties").is_file():
        manager = shutil.which("sdkmanager.bat" if WINDOWS else "sdkmanager")
        if not manager:
            raise SystemExit("::error::Android SDK Manager is missing from PATH")
        run(manager, "--channel=3", f"ndk;{version}")
    if not (ndk / "source.properties").is_file():
        raise SystemExit(f"::error::SDK Manager did not install ndk;{version} on {host}")
    return ndk


def fetch(repo, commit, folder, sparse=False):
    run("git", "init", "-q", folder)
    run("git", "-C", folder, "remote", "add", "origin", f"https://github.com/{repo}.git")
    if sparse:
        run("git", "-C", folder, "sparse-checkout", "set", "--cone",
            "llvm", "clang", "cmake", "third-party")
    run("git", "-C", folder, "fetch", "--depth=1", "--filter=blob:none", "origin", commit)
    run("git", "-C", folder, "checkout", "--detach", "FETCH_HEAD")
    if output("git", "-C", folder, "rev-parse", "HEAD") != commit:
        raise SystemExit("Source revision mismatch")


def build(source, revision, major, host):
    if source == "sr-tream":
        fetch("sr-tream/obfuscator", revision, "patches")
        upstream = output("git", "-C", "patches", "rev-parse", "HEAD:llvm-project")
        if major == 14:
            # Preserve the LLVM 14.0.5 release used by the original r25b build.
            upstream = "c12386ae247c0d46e1d513942e322e3a0510b126"
        fetch("llvm/llvm-project", upstream, "source", sparse=True)
        run("git", "-C", "source", "apply", "../patches/obfuscator.patch")
    else:
        fetch("luluovo1/Oboro", revision, "source", sparse=True)

    flags = [
        "-DCMAKE_BUILD_TYPE=Release", "-DLLVM_ENABLE_PROJECTS=clang",
        "-DLLVM_TARGETS_TO_BUILD=AArch64;ARM;X86", "-DLLVM_PARALLEL_LINK_JOBS=1",
        "-DLLVM_INCLUDE_TESTS=OFF", "-DLLVM_INCLUDE_EXAMPLES=OFF",
        "-DLLVM_INCLUDE_BENCHMARKS=OFF", "-DLLVM_ENABLE_TERMINFO=OFF",
        "-DLLVM_ENABLE_ZLIB=OFF", "-DLLVM_ENABLE_ZSTD=OFF", "-DLLVM_ENABLE_LIBXML2=OFF",
        "-DCLANG_DEFAULT_LINKER=lld", "-DCLANG_DEFAULT_CXX_STDLIB=libc++",
        "-DCLANG_DEFAULT_RTLIB=compiler-rt", "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
    ]
    if WINDOWS:
        flags += ["-DCMAKE_C_COMPILER=cl", "-DCMAKE_CXX_COMPILER=cl", "-DLLVM_ENABLE_LLD=OFF"]
    else:
        flags += ["-DCMAKE_C_COMPILER=clang", "-DCMAKE_CXX_COMPILER=clang++",
                  "-DLLVM_ENABLE_LLD=" + ("OFF" if MAC else "ON")]
    run("cmake", "-S", "source/llvm", "-B", "build", "-G", "Ninja", *flags)
    jobs = 2 if MAC or WINDOWS else min(4, os.cpu_count() or 2)
    run("cmake", "--build", "build", "--target", "clang", "--parallel", str(jobs))
    compiler = Path("build/bin/clang" + EXE).resolve()
    if MAC:
        run("strip", "-S", compiler)
        run("codesign", "--force", "--sign", "-", compiler)
    elif not WINDOWS:
        run("strip", compiler)
    if f"clang version {major}." not in output(compiler, "--version"):
        raise SystemExit("Built compiler major does not match the NDK")
    if WINDOWS:
        with compiler.open("rb") as binary:
            binary.seek(60)
            binary.seek(struct.unpack("<I", binary.read(4))[0] + 4)
            machine = struct.unpack("<H", binary.read(2))[0]
        if machine != (0xAA64 if "arm64" in host else 0x8664):
            raise SystemExit("Unexpected Windows compiler architecture")
    else:
        description = output("file", "-L", compiler)
        expected = ("arm64" if MAC else "aarch64") if "arm64" in host else ("x86_64" if MAC else "x86-64")
        if expected not in description:
            raise SystemExit(description)
    return compiler


def package_compiler(package, drivers, added_resources):
    """Overlay the files changed during assembly onto an identical stock NDK."""
    name = package.name + "-compiler"
    folder = Path("artifacts/compiler")
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / (name + ".tar.gz")
    files = set(drivers)
    if added_resources:
        files.add(added_resources)
    for pattern in ("LICENSE*.TXT", "NOTICE*", "LLVM-REVISION", "OLLVM-REVISION", "source.properties"):
        files.update(package.glob(pattern))
    with tarfile.open(archive, "w:gz") as bundle:
        for path in sorted(files):
            relative = path.relative_to(package)
            folder = "overlay" if relative.parts[0] == "toolchains" else "metadata"
            bundle.add(path, arcname=f"{name}/{folder}/{relative.as_posix()}")
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    archive.with_suffix(".gz.sha256").write_bytes(f"{digest}  {archive.name}\n".encode())


def main():
    version = os.environ["NDK_VERSION"]
    revision = os.environ["RELEASE_REVISION"]
    host = os.environ["HOST"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or not re.fullmatch(r"v[1-9][0-9]*", revision):
        raise SystemExit("::error::Use a numeric SDK package ID such as 25.1.8937393 and a revision such as v1.")
    ndk = install_ndk(version, host)
    properties = (ndk / "source.properties").read_text()
    if not re.search(rf"(?m)^Pkg.Revision\s*=\s*{re.escape(version)}(?:-\S+)?\s*$", properties):
        raise SystemExit("Installed NDK revision mismatch")
    prebuilt = ndk / "toolchains/llvm/prebuilt"
    clang, = prebuilt.glob("*/bin/clang" + EXE)
    stock = output(clang, "--version")
    print(stock, flush=True)
    major = int(re.search(r"clang version (\d+)", stock)[1])
    source, commit = select_source(major, os.environ["OLLVM"])
    name = f"ndk-{version}-{source.lower()}-{host}"
    tag = f"{name}-{revision}"
    print(f"Building {tag} with LLVM {major} from {commit}", flush=True)
    compiler = build(source, commit, major, host)
    package = Path(name).resolve()
    shutil.copytree(ndk, package, symlinks=True)
    target = package / clang.relative_to(ndk)
    resources = Path(output(target, "-print-resource-dir")).resolve()
    resources.relative_to(package)
    drivers = {target.resolve(), target.with_name("clang++" + EXE).resolve()}
    for destination in drivers:
        destination.relative_to(package)
        destination.unlink(missing_ok=True)
        shutil.copy2(compiler, destination)
    expected = Path(output(target, "-print-resource-dir")).resolve()
    expected.relative_to(package)
    added_resources = None
    if expected != resources and not expected.exists():
        added_resources = expected
        expected.parent.mkdir(parents=True, exist_ok=True)
        if WINDOWS:
            shutil.copytree(resources, expected)
        else:
            expected.symlink_to(os.path.relpath(resources, expected.parent))
    if not (expected / "include").is_dir():
        raise SystemExit("Missing Clang resource headers")
    for project in ("llvm", "clang"):
        shutil.copyfile(f"source/{project}/LICENSE.TXT", package / f"LICENSE-{project.upper()}.TXT")
    for notice in Path("source/llvm/lib/Transforms").rglob("LICENSE-OBFUSCATOR.TXT"):
        shutil.copy2(notice, package)
    if source == "sr-tream":
        shutil.copy2("patches/obfuscator.patch", package)
    llvm = output("git", "-C", "source", "rev-parse", "HEAD")
    (package / "LLVM-REVISION").write_text(llvm + "\n")
    (package / "OLLVM-REVISION").write_text(commit + "\n")

    Path("smoke.cpp").write_text('#include <string>\nextern "C" int smoke(int n) { return std::to_string(n).size(); }\n')
    flags = ["-irobf-cse"] if source == "Oboro" else ["-fla", "-bcf", "-sub", "-split", "-sobf"]
    args = [arg for flag in flags for arg in ("-mllvm", flag)]
    run(target.with_name("clang++" + EXE), "--target=aarch64-linux-android21",
        "-O2", "-shared", "-fPIC", "-Wl,--no-undefined", *args, "smoke.cpp", "-o", "libsmoke.so")
    header = Path("libsmoke.so").read_bytes()[:20]
    if header[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<HH", header, 16) != (3, 183):
        raise SystemExit("Expected an Android ARM64 shared library")
    if os.environ["OUTPUT_MODE"] in ("compiler-only", "both"):
        package_compiler(package, drivers, added_resources)
    with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
        print(f"package={name}\ntag={tag}\nsource={source}\ncommit={commit}\nmajor={major}", file=stream)


if __name__ == "__main__":
    main()
