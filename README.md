# Android NDK toolchains

These custom Android NDK builds run on **Apple Silicon macOS**. Both compiled and linked a small Android `arm64-v8a` shared library locally. The archives retain the NDK directory name `darwin-x86_64` even though the Clang binaries are ARM64.

| NDK | Clang | Archive |
| --- | --- | --- |
| r30 Beta 2 (30.0.15729638-beta2) | 21.0.0git | `ndk-r30-beta2-ollvm-macos-arm64.tar.gz` |
| r25b (25.1.8937393) | 14.0.5 | `ndk-r25b-ollvm-macos-arm64.tar.gz` |

See [GitHub Releases](https://github.com/NKR00711/android-ndk-toolchains/releases) for available archives and SHA-256 checksums.

## r30 Beta 2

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

## r25b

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

Each archive includes its own `NOTICE` and `NOTICE.toolchain`. The repository contains the [r25b NDK notices](notices/r25b/NOTICE), [r25b toolchain notices](notices/r25b/NOTICE.toolchain), [r30 Beta 2 NDK notices](notices/r30-beta2/NOTICE), and [r30 Beta 2 toolchain notices](notices/r30-beta2/NOTICE.toolchain).
