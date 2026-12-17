@echo off
echo Launching native MuJoCo 4.2.0 3D Physics Viewer (Gazebo-style) via WSLg...
echo Tip: Ctrl + Right-Click drag on head to apply external push force!
wsl -d Ubuntu-24.04 -- bash -lc "export DISPLAY=:0; ~/venvs/cinnamoroll-sim/bin/python -m mujoco.viewer --mjcf=/mnt/d/Workspace/01_Projects/玩偶/sim/models/cinnamoroll_5dof_freebase.xml"
