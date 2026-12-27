# Android NDK toolchains

Download a prebuilt toolchain and its SHA-256 checksum from [Releases](https://github.com/NKR00711/android-ndk-toolchains/releases), or build a custom NDK with [GitHub Actions](https://github.com/NKR00711/android-ndk-toolchains/actions/workflows/build-ndk-ollvm.yml).

## Run a build

1. Open **Actions → Build Android NDK with OLLVM → Run workflow**.
2. Select `main`. For a first build, keep the default NDK, source, host and revision, then clear **Publish a GitHub release** to try an artifact-only build.
3. Click **Run workflow**. After the build succeeds, open the run summary and download the desired ZIP under **Artifacts**. Each ZIP contains a `.tar.gz` archive and its `.sha256` checksum.

| Input | Default | What to enter |
| --- | --- | --- |
| NDK package ID | `25.1.8937393` | Three numeric components from the SDK package ID. Omit the `ndk;` prefix and any beta suffix. |
| OLLVM source | `Auto` | Detect the bundled Clang major or explicitly choose `sr-tream` or `Oboro`. |
| Compiler host | `linux-x86_64` | Select the machine that will run the compiler. |
| Packages to upload | `full` | Choose `full`, `compiler-only`, or `both`. Each package has its own download and checksum. |
| Publish a GitHub release | Enabled | Publish the selected packages after verification. Only runs from `main` can publish. |
| Release revision | `v1` | Use `v` followed by a positive integer, such as `v2`, for a new release of the same combination. |

## NDK versions and OLLVM sources

The [build script](.github/scripts/build_ndk.py) reads the stock NDK’s Clang major before building. **Auto** uses the following mapping. A manual choice must match the same mapping. The script stops early if the selected host lacks the requested package or the compiler has no matching source.

| Bundled Clang major | Auto selects | Example package IDs |
| --- | --- | --- |
| 14 | [sr-tream](https://github.com/sr-tream/obfuscator) | r25b `25.1.8937393` |
| 15, 16, 17, 18, 22 | sr-tream | Any available package with one of these Clang majors |
| 21 | [Oboro](https://github.com/luluovo1/Oboro) | r30 Beta 2 `30.0.15729638`, r30 stable `30.0.16248370` |
| All others, including 19 and 20 | Unsupported | — |

For SDK Manager hosts, run `sdkmanager --list --channel=3` and look for entries beginning with `ndk;`. The workflow pins source commits. Each generated archive records them in `LLVM-REVISION` and `OLLVM-REVISION`.

## Compiler hosts

| Workflow selection | Host and requirements |
| --- | --- |
| `linux-x86_64` | Linux on Intel or AMD x86-64 |
| `linux-arm64` | Experimental. Only r31 Beta 1 (`31.0.16996043`) is configured for download. The Clang version check still applies. |
| `macos-arm64` | macOS on Apple Silicon |
| `macos-x86_64` | macOS on Intel |
| `windows-x86_64` | Windows on Intel or AMD x86-64 |
| `windows-arm64-hybrid` | Experimental. Native ARM64 Clang with x64 NDK helper tools running under Windows emulation. |

These are configured build options. Full builds across all host and NDK combinations remain unverified. Each build checks the compiler’s host architecture and compiles and links a C++ shared library for Android `arm64-v8a` at API 21. The smoke test checks the ELF header. Device execution and individual pass effects require separate testing.

## Updating an installed NDK

Choose **compiler-only** if you already have the exact NDK package ID on the selected host. Choose **both** to make the small update and the full toolchain available separately. Both modes still build and test Clang against a complete NDK on the runner.

The `-compiler.tar.gz` archive contains an `overlay/` directory with the replacement compiler files and any required resource link or directory. On macOS and Linux, `clang` and `clang++` often point to one versioned executable. The overlay replaces that executable and uses the existing links. The `metadata/` directory records the source revisions, NDK version and notices.

1. Verify the checksum and extract the compiler archive into an empty directory.
2. Compare `metadata/source.properties` with the installed NDK’s `source.properties`. Check that the host and compiler layout match. If they differ, use the full package.
3. Back up the files you will replace. Merge the contents of `overlay/` into the NDK root (the directory containing `source.properties`), preserving links. On macOS or Linux, run `cp -a overlay/. "$NDK_ROOT/"` from the extracted package directory with `NDK_ROOT` set to the matching installation.
4. Check `clang --version` using the installed compiler path, then rebuild your native project.

## Releases and checksums

For example, `25.1.8937393` with `Auto`, `linux-x86_64` and `v1` produces the tag `ndk-25.1.8937393-sr-tream-linux-x86_64-v1`. Download both assets into the same directory and verify the archive before extraction.

```sh
# Linux
sha256sum -c ndk-25.1.8937393-sr-tream-linux-x86_64.tar.gz.sha256

# macOS
shasum -a 256 -c ndk-25.1.8937393-sr-tream-linux-x86_64.tar.gz.sha256
```

On Windows, compare the output of `Get-FileHash -Algorithm SHA256 <archive>` in PowerShell with the digest in the companion file. Substitute your downloaded archive’s filename for `<archive>`.

The [workflow](.github/workflows/build-ndk-ollvm.yml) retains build artifacts for 30 days, including when publication fails. Publishing uses the repository’s built-in GitHub token. It verifies all selected asset digests before publishing the draft. Reruns can resume a draft. If an existing published tag has different files, increment the revision. If the workflow or build script changed on `main` during a build, start a fresh run.

## Earlier Apple Silicon builds

The following two macOS archives predate the configurable workflow. Both compiled and linked a small Android `arm64-v8a` shared library locally. The archives retain the NDK directory name `darwin-x86_64` even though the Clang binaries are ARM64.

| NDK | Clang | Archive |
| --- | --- | --- |
| r30 Beta 2 (30.0.15729638-beta2) | 21.0.0git | `ndk-r30-beta2-ollvm-macos-arm64.tar.gz` |
| r25b (25.1.8937393) | 14.0.5 | `ndk-r25b-ollvm-macos-arm64.tar.gz` |

### r30 Beta 2

Clang reports [luluovo1/ollvm-ndk30-based-on-llvm21 at eb1f13b](https://github.com/luluovo1/ollvm-ndk30-based-on-llvm21/commit/eb1f13bcb808682370a5b803cf996dd08f1a1d76) as its source. The compiler loads `/opt/homebrew/opt/zstd/lib/libzstd.1.dylib`. Install `zstd` with Homebrew if that library is missing.

The following options appear in Clang’s `-mllvm --help-hidden` output. The local smoke test checked ARM64 compilation and linking. Individual pass effects have not been verified.

| LLVM option | Function |
| --- | --- |
| `-irobf` | Enable IR obfuscation |
| `-irobf-fla` | Control-flow flattening |
| `-irobf-bcf` | Bogus control flow |
| `-irobf-icall` | Indirect calls |
| `-irobf-indbr` | Indirect branches |
| `-irobf-indgv` | Indirect global variable access |
| `-irobf-cfe` | Floating-point constant encryption |
| `-irobf-cie` | Integer constant encryption |
| `-irobf-cse` | String constant encryption |
| `-irobf-rtti` | Runtime type information removal |

### r25b

The original OLLVM fork and revision are unknown for this older build.

Pass each option through Clang with `-mllvm`. The options below are reported by this compiler's `-mllvm --help-hidden` output and were accepted together in an Android ARM64 compile-and-link smoke test.

| Clang arguments | Pass |
| --- | --- |
| `-mllvm -fla` | Control-flow flattening |
| `-mllvm -bcf` | Bogus control flow |
| `-mllvm -sub` | Instruction substitution |
| `-mllvm -split` | Basic-block splitting |
| `-mllvm -sobf` | String obfuscation |

The compiler also lists `-bcf_loop=<count>`, `-bcf_prob=<percent>`, `-sub_loop=<count>`, and `-split_num=<count>`. Pass each tuning option through Clang with its own `-mllvm`.

## Licensing

Each full NDK archive includes its own `NOTICE` and `NOTICE.toolchain`. The repository contains the [r25b NDK notices](notices/r25b/NOTICE), [r25b toolchain notices](notices/r25b/NOTICE.toolchain), [r30 Beta 2 NDK notices](notices/r30-beta2/NOTICE), and [r30 Beta 2 toolchain notices](notices/r30-beta2/NOTICE.toolchain).
