# NOMAD

Navigation & Odometry Mobile Autonomous Demonstrator.

Tracked mobile base for ROS 2 localization and navigation: a Raspberry Pi 5, an LD19 lidar, a DFRobot Devastator chassis, and a Seeed Studio MAKER MDD3A motor driver. Target stack is Ubuntu 24.04 and ROS 2 Jazzy, with `slam_toolbox` and Nav2.

Owner: [FetaCheese420](https://github.com/FetaCheese420)

Documentation: <https://fetacheese420.github.io/nomad/>

## Preview the docs

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-docs.txt
NO_MKDOCS_2_WARNING=1 mkdocs serve
```

Open <http://127.0.0.1:8000/>.

The same strict build CI runs:

```bash
NO_MKDOCS_2_WARNING=1 mkdocs build --strict
```

`NO_MKDOCS_2_WARNING` silences a Material for MkDocs notice about MkDocs 2. With `--strict`, that notice fails the build.

GitHub Pages deploys from `main` via [`.github/workflows/docs.yml`](.github/workflows/docs.yml). In the repository settings, set Pages to **GitHub Actions**.
