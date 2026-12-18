# Setting up TailingsGuard on a new computer

TailingsGuard runs only in EcoStruxure Automation Expert (EAE); there is no other way to run it. EAE runs the data, the control logic, the pumps and valves,
the alarms, the approvals and the HMI. The only thing on the computer outside EAE is the pond model and its pumping
planner: a small background program with no window, which EAE starts and calls on every scan. After setup, you work in
EAE only.

```
EAE Studio ── deploys ──> Soft dPAC (Runtime Simulation) <── OPC UA, this PC only ──> TailingsGuard model (background)
                               │
                               └── EAE HMI: Overview, Approval, Pumps
```

The EAE solution comes ready in the repository, in `EAE_Solution/`: the application, its OPC UA link to the model,
the HMI and the HMI user are already in it. You only install the dependencies, open it, deploy and run. It runs the
simulated storm: 200 mm of rain, days 2 to 14, in about 2.8 minutes.

Setup takes about 30 minutes, most of it installing EAE. These steps were followed on 17 December 2026 with a fresh
clone of the repository: the storm ran on EAE with 0 data mismatches and matched the reference on all 3,456
scans (run without an approval).

## What you need

| | |
|---|---|
| Windows 10 or 11, 64-bit | EAE runs on Windows only |
| **EcoStruxure Automation Expert 25.0** (Buildtime, with a licence) | includes Runtime Simulation (the simulated Soft dPAC) and the Simulation HMI. The OPC UA client library `Standard.OPCUAClient` comes with it |
| **Python 3.9 or newer** from [python.org](https://www.python.org/downloads/) | tick **"Add python.exe to PATH"** in the installer. It runs the pond model that EAE calls |
| **Git** (or download the repository as a zip from GitHub) | to get the code |
| Internet, once | to download Python packages |

## 1. Get the code

In PowerShell:

```
cd $HOME
git clone https://github.com/ossara-studios/tailings-guard.git
cd tailings-guard
```

Keep it on the local disk: EAE does not open a solution inside a OneDrive folder. `C:\Users\<you>\tailings-guard`
is fine; a synced Documents or Desktop folder is not.

## 2. Install the dependencies

```
python -m pip install -r requirements.txt
python run_demo.py --model-install $HOME\TailingsGuardModel
powershell -ExecutionPolicy Bypass -File $HOME\TailingsGuardModel\autostart_on.ps1
```

1. The first command installs three Python packages. Install them into the main Python, not a virtual environment:
   the model runs on the main Python.
2. The second copies the pond model and planner to `TailingsGuardModel` and starts it in the background, with no
   window. EAE calls it on every scan.
3. The third makes it start with Windows (no admin rights needed; `autostart_off.ps1` undoes it). Without it,
   double-click `Start TailingsGuard model.cmd` in that folder after each restart.

**Check:** the last line of `TailingsGuardModel\model.log` says *Waiting for EAE*. The model listens on
`opc.tcp://127.0.0.1:48410/tailingsguard/model`, on this PC only.

## 3. Open the solution

In EAE Studio: **File > Open**, choose `EAE_Solution\TailingsGuard.sln` in the `tailings-guard` folder.

## 4. Build the HMI

**Home** tab, HMI group: **Build**. The Output window ends with *Build successfully finished*.

## 5. Start the simulated controller and deploy

On the **Deploy and Diagnostic** tab (profile **(Local Test)**):
1. Tick the device **EcoRT_0** (the Action menu stays grey until a device is ticked).
2. **Action > Runtime Simulation > Start**. EAE warns that a simulation may talk to real devices: click
   **Continue**. Here the only connection is the model on 127.0.0.1. A console window opens for the simulator; you
   can minimize it.
3. Click the green **action button** in the device row. EAE compiles (about 30 s), then asks you to log in: **Login**.
4. In the **Deploy To Run Assistant**, keep **Clean** and **Run** ticked. The first time, also tick **Deploy device
   configuration**: without it the OPC UA client stays off and nothing connects. Click **Deploy**.
5. If EAE warns that the boot project differs from the deployed application, tick **I have read the previous
   messages** and click **Deploy**.
6. Wait for the bar at the bottom to show **RUN application** (about a minute). **Don't press it yet.**

## 6. Start the HMI

1. In the **Solution Explorer**, expand **TailingsGuard > Canvases**, right-click **1280x980** and choose
   **Start Local HMI**.
2. Sign in as **`tester`** (the password is given with the submission). If no window appears, look for it on the
   taskbar: it can open minimized.
3. The Overview says **NO DATA: waiting for the controller and the model**. That is expected until the next step.

## 7. Run

1. In the Studio, press **RUN application**.
2. On the HMI the day counter starts and the pond level moves. The model's log (`TailingsGuardModel\model.log`) shows
   the steps, with *data mismatches 0*.
3. About 17 seconds in (day 3, 05:00), the planner asks to pump more than the plant needs: Overview shows
   **WAITING FOR YOU**. Open **Approval** and press **Approve**. The pumps go to 2.0 m³/s at once.
4. Watch the storm on **Overview**. Approved early, the pond peaks just under 8 m, and the red dam-wall pressure
   alarm clears before day 14. If nobody approves, the pond goes over 8 m and is still red at the end: the
   very-high-level alarm warns, but nothing overrides the operator.

The run ends on day 14 after about 2.8 minutes. The model saves it to
`TailingsGuardModel\results\eae_run_S2_demo.csv`.

**To run again:** click the green action button and deploy again (steps 5.3 to 5.6; device configuration no longer
needs to be ticked), then press **RUN application**. EAE puts the model back to the first step itself. The HMI can stay
open.

## Optional: check the run against the reference

```
python run_demo.py --compare-eae $HOME\TailingsGuardModel\results\eae_run_S2_demo.csv --live-scenario S2_demo --operator-delay-h 1
```

`--operator-delay-h` is how long after the prompt the approval came, in simulated hours. Pressing Approve within a few
seconds is about 1 to 16 simulated hours, so look at the first day the pumps go above 1.1 m³/s in the CSV. If nobody
approved, use `--operator-delay-h 100000`: every scan should match exactly.

## After updating the code

After `git pull`: run `python run_demo.py --model-install $HOME\TailingsGuardModel` (replaces and restarts the
model), then reopen the solution and do steps 4 to 7.

## If something goes wrong

| Symptom | Fix |
|---|---|
| EAE will not open the solution | Is the folder inside OneDrive? Clone it to a local folder (step 1) |
| HMI stays on NO DATA after RUN | Is the model running? `model.log` should say *Waiting for EAE* or show steps. Start it with `Start TailingsGuard model.cmd` |
| OPC UA blocks give -100 | the client is off: deploy again with **Deploy device configuration** ticked |
| The HMI does not accept the sign-in | add your own user: **View > User Management**, **<new user>**, a password of 8 or more characters with an uppercase letter, a lowercase letter and a symbol; then Build the HMI again |
| Runtime log | `%LOCALAPPDATA%\Schneider Electric\LocalTest\<solution>\EcoRT_0\log\log.txt` |

More detail, block by block, is in `eae/BUILD_GUIDE.md`.
