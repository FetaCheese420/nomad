# NOMAD

Navigation & Odometry Mobile Autonomous Demonstrator.

Tracked mobile base for ROS 2 localization and navigation: a Raspberry Pi 5, an LD19 lidar, a DFRobot Devastator chassis, and a Seeed Studio MAKER MDD3A motor driver. Target stack is Ubuntu 26.04.1 LTS (Resolute) and ROS 2 Lyrical Luth (LTS until May 2031), with `slam_toolbox` and Nav2.

ROS 2 packages are in `ros2_ws/src/` (`nomad_description`, `nomad_ld19_driver`, `nomad_motor_driver`, `nomad_dashboard`, `nomad_bringup`). The Pi image script is `scripts/setup-pi5.sh` (`--upgrade` is opt-in). Phase 1 motor commands use 20 kHz RP1 sysfs PWM on GPIOs 12/13/18/19, a hard 50% duty cap, 0.50 duty/s slew, and a 0.5 s `cmd_vel` watchdog, because the 3S pack is above the motor rating. The lidar driver publishes a fixed 450-bin `/scan` from `/dev/ld19`. The motor tests do not need ROS:

```bash
python3 -m pytest ros2_ws/src/nomad_motor_driver/test
```

Owner: [FetaCheese420](https://github.com/FetaCheese420)

Documentation: <https://fetacheese420.github.io/nomad/>

Bench sheet: [Quick reference](docs/quick-reference.md). Commissioning order: [Runbook](docs/runbook/index.md). The published site is the link above.

## Preview the docs

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --require-hashes -r requirements-docs.lock
zensical serve
```

Open <http://127.0.0.1:8000/>.

GitHub Pages publishes the Zensical build from `mkdocs.yml`. The same strict build CI runs:

```bash
zensical build --strict
```

`zensical build --strict` exits non-zero when validation finds a broken link, a missing image, or another issue. Without `--strict`, those stay warnings and the build still exits 0.

MkDocs stays a compatibility check until Zensical is stable. `NO_MKDOCS_2_WARNING=1` only mutes Material's MkDocs 2.0 banner. `--strict` still fails on every real build warning.

```bash
NO_MKDOCS_2_WARNING=1 mkdocs build --strict
```

GitHub Pages deploys from `main` via [`.github/workflows/ci.yml`](.github/workflows/ci.yml), and only after every check below has passed. In the repository settings, set Pages to **GitHub Actions**.

## Checks

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every pull request, on pushes to `main`, and on `workflow_dispatch`. A failure names the file, the line, and the reason. Deploy runs only for a push to `main`.

The ROS jobs use the official `ros:lyrical` image, pinned by the multi-arch index digest in [`docker/Dockerfile`](docker/Dockerfile). That index contains `linux/amd64` and `linux/arm64`. It is Ubuntu 26.04 with ROS 2 Lyrical (`ROS_DISTRO=lyrical`). Dependabot's docker ecosystem updates the Dockerfile. It does not edit a workflow `container:` key, so [`scripts/check_supply_chain.py`](scripts/check_supply_chain.py) fails if `ci.yml` and the Dockerfile disagree. After a Dockerfile bump, run `python3 scripts/sync_ros_image_pin.py` and commit the workflow.

Non-ROS Python jobs use 3.14. That matches Ubuntu 26.04 and ROS 2 Lyrical. The hash locks install on 3.14. Ruff and mypy keep a 3.12 syntax target in `pyproject.toml` so parenthesized `except` clauses stay valid on either interpreter. ROS jobs use the interpreter inside `ros:lyrical`.

Mark these status checks required in branch protection. On a pull request they are listed as `zensical`, `mkdocs`, `ros (x86_64)`, `ros (arm64)`, `urdf (x86_64)`, `urdf (arm64)`, `launch (x86_64)`, `launch (arm64)`, `sil (x86_64)`, `sil (arm64)`, `params`, `ruff`, `mypy`, `bandit`, `shellcheck`, `yamllint`, `actionlint`, `privacy`, and `kicad`. The branch protection search may prefix the workflow, as in `ci / zensical`. Do not mark `deploy`, `pages`, or `links` required: `deploy` and `pages` are skipped on pull requests, and `links` runs on a nightly schedule so an external site outage cannot block a merge. Internal links stay blocking: `zensical build --strict` and `mkdocs build --strict` fail on a broken site link.

`ros`, `urdf`, `launch`, and `sil` each run on `ubuntu-24.04` (`x86_64`) and `ubuntu-24.04-arm` (`arm64`). Both architectures are required.

Reproduce each job from the repository root. ROS snippets start with the image pin from `docker/Dockerfile`.

Python jobs install the hash lock with `--require-hashes`. `requirements-docs.in` and `requirements-ci.in` keep the upper bounds. `requirements-docs.txt` and `requirements-ci.txt` are the `pip-compile --generate-hashes` output. `requirements-docs.lock` and `requirements-ci.lock` are symlinks to those files. Dependabot's pip updater recompiles a `*.txt` lock from the matching `*.in` file and does not fetch a `.lock` suffix, so CI installs the symlink and still tracks the file Dependabot updates. Regenerate from a venv:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pip-tools
bash scripts/lock_requirements.sh
```

`zensical` and `mkdocs`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --require-hashes -r requirements-docs.lock
zensical build --strict
NO_MKDOCS_2_WARNING=1 mkdocs build --strict
```

`links` is [`.github/workflows/links.yml`](.github/workflows/links.yml). It runs nightly and on `workflow_dispatch`, not on pull requests. It uses [lychee-action](https://github.com/lycheeverse/lychee-action) to check `http` and `https` URLs, retries, and accepts 200-299 and HTTP 429. Loopback URLs are excluded. `www.raspberrypi.com` is excluded because it returns 403 to link checkers. Internal links are the strict builds above.

```bash
docker run --rm -v "$PWD":/work -w /work lycheeverse/lychee \
  --no-progress --max-retries 6 --retry-wait-time 2 --accept 200..=299,429 \
  --exclude-loopback --exclude '^https://www\.raspberrypi\.com/' \
  --scheme http --scheme https .
```

`ros` builds in the pinned image, then runs `colcon test` and `colcon test-result --verbose`. `PYTHONWARNINGS=error` is not set: colcon executes `setup.py`, and setuptools emits deprecation warnings from its own submodules. The Python gates are ruff and the ament linters. The motor tests run here, plus `ament_copyright`, `ament_flake8`, `ament_pep257`, and `ament_xmllint`. A skipped test fails the job. On a machine without those ament packages, `pytest` skips only the linter modules. The SIL launch test is not in `test/`, so this job does not collect it. The job skips `slam_toolbox` because it does not start that node; `package.xml` still declares the exec depend for the Pi install.

```bash
image=$(awk '/^FROM / { print $2; exit }' docker/Dockerfile)
docker run --rm -v "$PWD":/ws -w /ws "$image" bash -lc '
set -euo pipefail
set +u
source /opt/ros/lyrical/setup.bash
set -u
apt-get update
rosdep update
rosdep install --from-paths ros2_ws/src --ignore-src -y --rosdistro lyrical --skip-keys slam_toolbox
cd ros2_ws
colcon build --event-handlers console_direct+ --symlink-install
colcon test --event-handlers console_direct+ --python-testing pytest
colcon test-result --verbose
'
```

`urdf`:

```bash
image=$(awk '/^FROM / { print $2; exit }' docker/Dockerfile)
docker run --rm -v "$PWD":/ws -w /ws "$image" bash -lc '
set -euo pipefail
apt-get update
apt-get install -y ros-lyrical-xacro
set +u
source /opt/ros/lyrical/setup.bash
set -u
bash scripts/check_urdf.sh ros2_ws/src/nomad_description/urdf/nomad.urdf.xacro
'
```

`launch` builds the workspace, then `ros2 launch --show-args` on both launch files. `slam_toolbox` is skipped in this job because `--show-args` does not start it. The `ros` and `sil` jobs skip it for the same reason.

`sil` is the dry-run bringup smoke test (`launch_testing`). `use_lidar` is false because no physical `/dev/ld19` UART exists in CI (`nomad_ld19_driver` is built and unit-tested in the `ros` job). `ros2 bag play --loop` feeds `ros2_ws/src/nomad_bringup/bags/ld19_synth`, a few seconds of synthetic `sensor_msgs/LaserScan` (`laser_frame`, 10 Hz, 0.02–12 m, 450 points). The test requires `/scan` near 10 Hz, TF `base_footprint` → `base_link` → `laser_frame`, and `/nomad_motor_driver/duty` that is nonzero, capped at 50%, pairwise slew-limited at 0.50 duty/s, inactive-channel silent, fail-closed on `NaN`/`Inf`/`1e308`, and zero within 0.65 s after `cmd_vel` stops. A separate case requires `dry_run:=false` to refuse start without RP1 PWM sysfs. slam_toolbox lifecycle wiring is inspected from the launch file so the `sil` job can skip that package. Regenerate the bag with `python3 tools/generate_ld19_bag.py` inside the same image.

```bash
image=$(awk '/^FROM / { print $2; exit }' docker/Dockerfile)
docker run --rm -v "$PWD":/ws -w /ws "$image" bash -lc '
set -euo pipefail
set +u
source /opt/ros/lyrical/setup.bash
set -u
apt-get update
rosdep update
rosdep install --from-paths ros2_ws/src --ignore-src -y --rosdistro lyrical --skip-keys slam_toolbox
cd ros2_ws
colcon build --event-handlers console_direct+ --symlink-install
set +u
source install/setup.bash
set -u
cd /ws
timeout 360 python3 -m pytest ros2_ws/src/nomad_bringup/sil --tb=short -ra
'
```

`params`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --require-hashes -r requirements-ci.lock
python3 scripts/check_params.py
python3 -m unittest -v scripts/test_check_params.py
python3 -m unittest -v scripts/test_setup_pi5.py
```

`kicad` runs ERC, DRC, and schematic PDF/SVG export in the official KiCad 10 image, pinned by tag and digest in [`scripts/check_supply_chain.py`](scripts/check_supply_chain.py). ERC errors and DRC errors fail the job. Warnings are uploaded. Schematic parity is not checked until the board is placed.

`ruff`, `mypy`, `bandit`, `shellcheck`, `yamllint`, `actionlint`, and `privacy`:

```bash
pip install --require-hashes -r requirements-ci.lock
ruff check --output-format=github .
ruff format --check .
mypy
bandit -q -r ros2_ws/src/nomad_dashboard/nomad_dashboard
shellcheck -f gcc scripts/setup-pi5.sh scripts/gate.sh \
  scripts/check_urdf.sh scripts/check_launch.sh \
  scripts/lock_requirements.sh
yamllint -f parsable .github mkdocs.yml .pre-commit-config.yaml \
  ros2_ws/src/nomad_bringup/config
python3 scripts/check_supply_chain.py
python3 -m unittest -v scripts/test_check_supply_chain.py
python3 scripts/sync_ros_image_pin.py
actionlint -color
python3 -m unittest -v scripts/test_check_privacy.py
python3 scripts/check_privacy.py
```

Optional local hooks: `pip install pre-commit && pre-commit install`. The config is [`.pre-commit-config.yaml`](.pre-commit-config.yaml).

The motor tests alone, without the container:

```bash
python3 -m pytest ros2_ws/src/nomad_motor_driver/test
```
