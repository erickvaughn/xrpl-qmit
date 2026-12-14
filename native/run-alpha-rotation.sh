#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PIN=5f17c293ab9a84bf7057388e1e1af7321a7593e3
patches=("${ROOT}/native/alpha-rotation.patch")
suites=(xrpl.app.MultiSign)
SOURCE="${ROOT}/native-work/rippled-alpha-rotation"
LOGS="${ROOT}/native-results/alpha-rotation"
JOBS="${QMIT_BUILD_JOBS:-3}"
mkdir -p "${LOGS}"
exec > >(tee "${LOGS}/runner.log") 2>&1

export GIT_TERMINAL_PROMPT=0
export CC=clang CXX=clang++
export CONAN_HOME="${ROOT}/native-work/conan-alpha-rotation"
mkdir -p "${CONAN_HOME}"

if [[ ! -d "${SOURCE}/.git" ]]; then
    git clone --no-checkout --filter=blob:none https://github.com/XRPLF/rippled.git "${SOURCE}"
fi
cd "${SOURCE}"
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
    sha256sum conan.lock "${patches[@]}"
    printf 'Suite: %s\n' "${suites[@]}"
} | tee "${LOGS}/environment.txt"

cp include/xrpl/protocol/detail/features.macro "${LOGS}/features.macro"
./conan/init.sh
# Use the recipe bundled at the pinned revision. Keep conan.lock enforced.
conan export external/lether
conan profile show --profile:all ci > "${LOGS}/conan-profile.txt"
conan install . --profile:all ci --build=missing \
    --options:host='&:tests=True' --options:host='&:xrpld=True' \
    --settings:all build_type=Release --conf:all tools.build:jobs="${JOBS}" \
    --format=json > "${LOGS}/conan-graph.json"
cmake -S . -B build -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE=build/generators/conan_toolchain.cmake \
    -DCMAKE_BUILD_TYPE=Release -Dxrpld=ON -Dtests=ON

git apply --check "${patches[@]}"
git apply "${patches[@]}"
# 5f17c29's overlay test double lacks the pure ReadView::pred override.
# Forward to the wrapped view like succ. Keep this test-only change in tested.patch.
git apply - <<'QMIT_COMPAT'
diff --git a/src/test/overlay/UOVPeerGate_test.cpp b/src/test/overlay/UOVPeerGate_test.cpp
index 8922f6a..df86f51 100644
--- a/src/test/overlay/UOVPeerGate_test.cpp
+++ b/src/test/overlay/UOVPeerGate_test.cpp
@@ -813,6 +813,12 @@ class UOVPeerGate_test : public beast::unit_test::Suite
             return base_.succ(key, last);
         }
 
+        [[nodiscard]] std::optional<key_type>
+        pred(key_type const& key, std::optional<key_type> const& first) const override
+        {
+            return base_.pred(key, first);
+        }
+
         [[nodiscard]] SLE::const_pointer
         read(Keylet const& k) const override
         {
QMIT_COMPAT
git diff --check
git diff > "${LOGS}/tested.patch"
git diff --name-only -z | xargs -0 clang-format --dry-run --Werror
cmake --build build --target xrpld --parallel "${JOBS}" 2>&1 | tee "${LOGS}/build.log"
status=0
for suite in "${suites[@]}"; do
    log="${LOGS}/${suite}.log"
    if ! build/xrpld --unittest="${suite}" --unittest-jobs=1 2>&1 | tee "${log}"; then
        status=1
    fi
    if ! grep -E '1 suite, [1-9][0-9]* cases, [1-9][0-9]* tests total, 0 failures' "${log}" >> "${LOGS}/counts.txt"; then
        echo "Missing passing summary for ${suite}" >&2
        status=1
    fi
done
while IFS= read -r label; do
    if [[ $(grep -Fxc "xrpl.app.MultiSign ${label}" "${log}" || true) != 1 ]]; then
        echo "Missing or repeated case: ${label}" >&2
        status=1
    fi
done <<'QMIT_LABELS'
QMIT rotation original quorum
QMIT rotation replace list
QMIT rotation retired and short quorums
QMIT rotation restore master by quorum
QMIT regular key Falcon control
QMIT regular key replace Falcon
QMIT regular key replacement and master
QMIT_LABELS
exit "${status}"
