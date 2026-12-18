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

Setup takes about 30 minutes, most of it installing EAE. These steps were followed on a fresh EAE solution on
17 December 2026: the storm demo ran with an approval from the HMI and matched the reference on every scan.

## What you need

| | |
|---|---|
| Windows 10 or 11, 64-bit | EAE runs on Windows only |
| **EcoStruxure Automation Expert 25.0** (Buildtime, with a licence) | includes Runtime Simulation (the simulated Soft dPAC) and the Simulation HMI. The OPC UA client library `Standard.OPCUAClient` comes with it |
| **Python 3.9 or newer** from [python.org](https://www.python.org/downloads/) | tick **"Add python.exe to PATH"** in the installer. It runs the model and installs the application into EAE |
| **Git** (or download the repository as a zip from GitHub) | to get the code |
| Internet, once | to download Python packages |

## 1. Get the code

In PowerShell:

```
cd $HOME
git clone https://github.com/ossara-studios/tailings-guard.git
cd tailings-guard
```

## 2. Install the Python packages

```
python -m pip install -r requirements.txt
```

Install them into the main Python, not a virtual environment: the model runs on the main Python, so it keeps working
even if the project folder is moved or deleted. (The one-click scripts in the README use a `.venv` for the offline
analysis; that is separate, and does not run TailingsGuard.) Run the commands of steps 3 and 5 from the `tailings-guard` folder.

## 3. Install the model

```
python run_demo.py --model-install $HOME\TailingsGuardModel
powershell -ExecutionPolicy Bypass -File $HOME\TailingsGuardModel\autostart_on.ps1
```

The first command copies the pond model and planner to `TailingsGuardModel` and starts it in the background. The
second makes it start with Windows (no admin rights needed; `autostart_off.ps1` undoes it). Without autostart,
double-click `Start TailingsGuard model.cmd` in that folder after each restart.

**Check:** the last line of `TailingsGuardModel\model.log` says *Waiting for EAE*. The model listens on
`opc.tcp://127.0.0.1:48410/tailingsguard/model`, on this PC only.

## 4. Create the EAE solution

In EAE Studio:
1. **File > New**. Choose the template **EcoStruxure Automation Expert - Full Solution (Windows HMI)**.
2. **Name:** `TailingsGuard`. **Location:** a folder on the local disk, for example `C:\Users\<you>\EAE`. EAE does
   not accept a OneDrive folder (often the default location); it says so when you click Create.
3. Click **Create**. A properties wizard opens (company, author, resolution): click **Finish**. The installer sets the
   HMI screen size itself.
4. **File > Close**. The next step writes into the solution, so it must be closed.

## 5. Install the application into the solution

```
python run_demo.py --eae-install $HOME\EAE\TailingsGuard --live-scenario S2_demo
```

It ends with *S2_DEMO application written … Open the solution in EAE and deploy it.* This one command does what
would otherwise be done by hand in the Studio:
- adds the 38 control blocks, the wired application (`TSF_Site`), the data list and the scan loop on the Soft dPAC;
- adds the OPC UA client library and its editor, and sets the connection to the model (no security, this PC only);
- switches on the device's OPC UA client;
- writes the three HMI screens: Overview, Approval and Pumps;
- moves Runtime Simulation to port 51599 if 51499 is taken (an installed Soft dPAC service uses it).

`S2_demo` is the 200 mm storm, days 2 to 14 (about 2.8 minutes). The other stories are listed under "Other demos" below.

## 6. Open the solution and add an HMI user (once per solution)

1. **File > Open**, choose `TailingsGuard.sln` in the solution folder.
2. **View > User Management**. Click **<new user>**, type a name (4 or more characters) and press Enter.
3. Set a password (8 or more characters, with an uppercase letter, a lowercase letter and a symbol) and confirm it.
4. Click **OK**. The HMI asks for this user every time it starts.

## 7. Build the HMI

**Home** tab, HMI group: **Build**. The Output window ends with *Build successfully finished*. Do this after every
`--eae-install`.

## 8. Start the simulated controller and deploy

On the **Deploy and Diagnostic** tab (profile **(Local Test)**):
1. Tick the device **EcoRT_0** (the Action menu stays grey until a device is ticked).
2. **Action > Runtime Simulation > Start**. EAE warns that a simulation may talk to real devices: click
   **Continue**. Here the only connection is the model on 127.0.0.1. A console window opens for the simulator; you
   can minimize it.
3. Click the green **action button** in the device row. EAE compiles (about 30 s), then asks you to log in: **Login**.
4. In the **Deploy To Run Assistant**, keep **Clean** and **Run** ticked. The first time, also tick **Deploy device
   configuration**: without it the OPC UA client stays off and nothing connects. Click **Deploy**.
5. EAE warns that the boot project differs from the deployed application. Tick **I have read the previous messages**
   and click **Deploy**.
6. Wait for the bar at the bottom to show **RUN application** (about a minute). **Don't press it yet.**

## 9. Start the HMI

1. In the **Solution Explorer**, expand **TailingsGuard > Canvases**, right-click **1280x980** and choose
   **Start Local HMI**.
2. Sign in with the HMI user of step 6. If no window appears, look for it on the taskbar: it can open minimized.
3. The Overview says **NO DATA: waiting for the controller and the model**. That is expected until the next step.

## 10. Run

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

**To run again:** click the green action button and deploy again (step 8.3 to 8.6; device configuration no longer
needs to be ticked), then press **RUN application**. EAE puts the model back to the first step itself. The HMI can stay
open.

## Other demos

| Story | `--live-scenario` | Time on EAE |
|---|---|---|
| Extreme storm (200 mm) | `S2_demo` | about 2.8 min |
| Operation to closure | `T_PHASE_demo` | about 2.5 min |
| Sino-Metals, Zambia 2025 | `Z1_demo` | about 1.9 min |
| Brumadinho, Brazil 2019 | `B1_demo` | about 4.1 min |
| Chinchorro, Chile 2024 | `C1_demo` | about 1.6 min |

To switch: **File > Close**, run step 5 with the new name, open the solution, then steps 7 to 10. Or make one solution
per story (steps 4 to 6 for each) and open the one you want.

## Optional: check the run against the reference

```
python run_demo.py --compare-eae $HOME\TailingsGuardModel\results\eae_run_S2_demo.csv --live-scenario S2_demo --operator-delay-h 1
```

`--operator-delay-h` is how long after the prompt the approval came, in simulated hours. Pressing Approve within a few
seconds is about 1 to 16 simulated hours, so look at the first day the pumps go above 1.1 m³/s in the CSV. For an
exact, hands-off check, install with `--auto-approve` and compare with `--operator-delay-h 0`: every scan should match.

## After updating the code

After `git pull`:
1. `python run_demo.py --model-install $HOME\TailingsGuardModel` (replaces and restarts the model).
2. Close the solution in EAE, run step 5 again, open it, then steps 7 to 10.

## If something goes wrong

| Symptom | Fix |
|---|---|
| HMI stays on NO DATA after RUN | Is the model running? `model.log` should say *Waiting for EAE* or show steps. Start it with `Start TailingsGuard model.cmd` |
| OPC UA blocks give -100 | the client is off: deploy again with **Deploy device configuration** ticked |
| EAE says port 51499 is in use | run step 5 again with the solution closed: it moves the simulation to 51599 |
| `--eae-install` says "not an EAE solution folder" | give the folder that contains `TailingsGuard.sln`, and close the solution in EAE first |
| `--eae-install` says "the application already has other blocks" | use a new solution: the installer only writes into a new application or one it made |
| Runtime log | `%LOCALAPPDATA%\Schneider Electric\LocalTest\<solution>\EcoRT_0\log\log.txt` |

More detail, block by block, is in `eae/BUILD_GUIDE.md`.
