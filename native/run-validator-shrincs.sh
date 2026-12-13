#!/usr/bin/env bash
# Build XRPLF/rippled at the alphanet-shrincs pin and run the STValidation suite
# with native/validator-shrincs-roundtrip.patch applied.
# Run from the QMIT checkout inside the pinned XRPLF Nix image.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PIN=c9e7eeeb5ecf1ddd714aa3af2c01fb8f156d7438
PATCH="${ROOT}/native/validator-shrincs-roundtrip.patch"
SOURCE="${ROOT}/native-work/rippled-validator"
LOGS="${ROOT}/native-results/validator"
JOBS="${QMIT_BUILD_JOBS:-3}"
mkdir -p "${LOGS}"
exec > >(tee "${LOGS}/runner.log") 2>&1

export GIT_TERMINAL_PROMPT=0
export CC=clang CXX=clang++
export CONAN_HOME="${ROOT}/native-work/conan-validator"
mkdir -p "${CONAN_HOME}"

if [[ ! -d "${SOURCE}/.git" ]]; then
    git clone --no-checkout --filter=blob:none https://github.com/XRPLF/rippled.git "${SOURCE}"
fi
cd "${SOURCE}"
# The pin is on xrplf/alphanet-shrincs, not necessarily on the default branch.
git fetch --filter=blob:none origin "${PIN}"
git checkout --detach "${PIN}"
test "$(git rev-parse HEAD)" = "${PIN}"
test -z "$(git status --porcelain --untracked-files=no)"

command -v rustc
command -v cargo
{
    git rev-parse HEAD
    uname -a
    clang++ --version
    cmake --version
    ninja --version
    conan --version
    rustc --version
    cargo --version
    sha256sum conan.lock "${PATCH}"
    printf 'Compiler: clang; C++23; Release; xrpld=ON; tests=ON; jobs=%s\n' "${JOBS}"
    printf 'Rust crate crates/shrincs is required (rs-shrincs via Corrosion). No rust=OFF option on this pin.\n'
    printf 'Suite: xrpl.protocol.STValidation, including the validator-role SHRINCS round-trip case.\n'
} | tee "${LOGS}/environment.txt"

cp include/xrpl/protocol/detail/features.macro "${LOGS}/features.macro"
./conan/init.sh
conan profile show --profile:all ci > "${LOGS}/conan-profile.txt"
conan install . --profile:all ci --build=missing \
    --options:host='&:tests=True' --options:host='&:xrpld=True' \
    --settings:all build_type=Release --conf:all tools.build:jobs="${JOBS}" \
    --format=json > "${LOGS}/conan-graph.json"
cmake -S . -B build -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE=build/generators/conan_toolchain.cmake \
    -DCMAKE_BUILD_TYPE=Release -Dxrpld=ON -Dtests=ON

git apply --check "${PATCH}"
git apply "${PATCH}"
clang-format --dry-run --Werror src/test/protocol/STValidation_test.cpp
git diff --check

cmake --build build --target xrpld --parallel "${JOBS}" 2>&1 | tee "${LOGS}/patched-build.log"
build/xrpld --unittest=xrpl.protocol.STValidation --unittest-jobs=1 2>&1 | tee "${LOGS}/patched-validator.log"
printf 'PASS\n' > "${LOGS}/patched.status"
git diff -- src/test/protocol/STValidation_test.cpp > "${LOGS}/tested.patch"
