# 5-Minute Script: How Docker Containers Actually Work Under The Hood

- **Target Runtime**: ~5:00 (~780 spoken words @ ~155 WPM)
- **Style**: `d06_cad_cyanotype_light` (clean cyan schematic grid, `Inter` + `JetBrains Mono`, minimal text, zero HUD bloat)
- **Pacing**: 28 dynamic beats (~8–12s each), alternating between **Hero Metrics**, **Code Spotlights**, **Bar Comparisons**, **B-Roll**, **Live Web/Docs Scrolls**, and **Circular PiP**

---

## Beat-by-Beat Script & Visual Plan

### 0:00 – 0:30 | Hook: The Container Myth
| Beat | Time | Spoken Narration | Visual & Editing Direction |
|---|---|---|---|
| **1** | 0:00–0:09 | "Every time you run `docker run`, a full Linux environment spins up in less than half a second. Most developers assume Docker is just a lightweight virtual machine." | **Motion Card** (`metric: "400ms"`, `headline: "Instant Boot"`) + `server_rack` **Circular PiP (`LR`)** + `silk_air_whoosh_fast` |
| **2** | 0:09–0:19 | "If you open a container shell and run `ps`, you see PID 1, your own filesystem, and your own IP address. It looks completely isolated." | **Code Spotlight** (`$ docker exec -it app sh`, `PID 1: node server.js`, `IP: 172.17.0.2`) + `ceramic_keycap_thock` |
| **3** | 0:19–0:30 | "But here is the twist: there is no hypervisor, no virtual BIOS, and no second operating system running inside that container at all." | **Hero Metric** (`metric: "0 Hypervisors"`, `headline: "No Virtual Machine"`) + `clean_keynote_sub_hit` |

---

### 0:30 – 1:25 | Act 1: VMs vs. Containers (The Shared Kernel)
| Beat | Time | Spoken Narration | Visual & Editing Direction |
|---|---|---|---|
| **4** | 0:30–0:42 | "A traditional virtual machine virtualizes hardware. A hypervisor carves out virtual CPUs, virtual RAM, and boots a completely separate guest kernel on top." | **Comparison Bars** (`Full VM: 1.2 GB RAM / ~45s Boot` vs `Container: 18 MB RAM / <1s Boot`) + `cpu_microchip` **Circular PiP (`LR`)** |
| **5** | 0:42–0:54 | "That guest kernel duplicates scheduling, memory management, and disk drivers that your host machine is already running." | **B-Roll** (`pc_motherboard_ram_slots`) + `clean_whip_cut` |
| **6** | 0:54–1:09 | "A Docker container skips all of that. To the host Linux kernel, your containerized Node or Python app is literally just another normal process." | **Code Spotlight** (`Host ps aux -> PID 48291: node server.js`) + `code_spotlight_glide` |
| **7** | 1:09–1:25 | "In fact, Docker itself didn't invent containerization. It simply wrapped three existing Linux kernel primitives into one clean developer workflow: Namespaces, Cgroups, and OverlayFS." | **Motion Card** (`headline: "Three Kernel Primitives"`, `code: ["1. Namespaces", "2. Cgroups", "3. OverlayFS"]`) + `double_bubble_stagger` |

---

### 1:25 – 2:30 | Act 2: Linux Namespaces (The Illusion of Isolation)
| Beat | Time | Spoken Narration | Visual & Editing Direction |
|---|---|---|---|
| **8** | 1:25–1:38 | "First up: Namespaces. Namespaces control what a process is allowed to *see*. Without them, any process on Linux can inspect every other running program." | **Motion Card** (`headline: "Namespaces"`, `sublabel: "Controls Visibility"`) + `code_typing` **Circular PiP (`LL`)** |
| **9** | 1:38–1:53 | "When Docker starts a container, it asks the kernel to create a fresh PID namespace. Inside the container, your app thinks it is Process ID 1." | **Code Spotlight** (`Container: PID 1` vs `Host Kernel: PID 48291`) + `terminal_burst_type` |
| **10** | 1:53–2:07 | "At the exact same time, a Network Namespace gives the container its own virtual network card, routing table, and local loopback—connected to the host via a `veth` pair." | **Code Spotlight** (`veth0 <-> docker0 bridge <-> eth0`) + `water_droplet_blip` |
| **11** | 2:07–2:20 | "A Mount Namespace isolates the root filesystem, a UTS Namespace gives it a private hostname, and an IPC Namespace blocks shared memory leaks." | **Motion Card** (`code: ["PID  -> Process tree", "NET  -> Virtual NIC + IP", "MNT  -> Root filesystem", "UTS  -> Private hostname"]`) |
| **12** | 2:20–2:30 | "You can even create a mini container right now without Docker installed, using a single Linux command called `unshare`." | **Code Spotlight** (`$ unshare --pid --net --mount --fork /bin/sh`) + `emerald_success_spark` |

---

### 2:30 – 3:25 | Act 3: Control Groups / cgroups (Resource Limits)
| Beat | Time | Spoken Narration | Visual & Editing Direction |
|---|---|---|---|
| **13** | 2:30–2:42 | "Namespaces solve visibility, but they don't stop a buggy container from eating 100% of your server's CPU or crashing the host with a memory leak." | **B-Roll** (`stressed_frustrated_developer`) + `soft_analog_error_buzz` |
| **14** | 2:42–2:55 | "That is the job of Control Groups, or cgroups. If Namespaces control what a process can *see*, cgroups control how much hardware it can *use*." | **Motion Card** (`headline: "Control Groups (cgroups)"`, `sublabel: "Controls Resource Usage"`) + `server_rack` **Circular PiP (`LR`)** |
| **15** | 2:55–3:10 | "When you pass `--memory=512m` or `--cpus=1.5`, Docker writes those exact numbers into the kernel's `/sys/fs/cgroup` virtual files." | **Code Spotlight** (`$ docker run --memory=512m --cpus=1.5 api`, `-> /sys/fs/cgroup/memory.max = 536870912`) + `precision_odometer_roll` |
| **16** | 3:10–3:25 | "If your container crosses that memory ceiling, the Linux kernel's Out-Of-Memory killer terminates only that cgroup—leaving every other container on the machine untouched." | **Motion Card** (`metric: "OOM Killed"`, `headline: "Isolated Blast Radius"`) + `clean_keynote_sub_hit` |

---

### 3:25 – 4:15 | Act 4: OverlayFS & Image Layers (Storage Magic)
| Beat | Time | Spoken Narration | Visual & Editing Direction |
|---|---|---|---|
| **17** | 3:25–3:38 | "Third: how can you launch twenty containers from a one-gigabyte image without copying twenty gigabytes of files on disk?" | **Hero Metric** (`metric: "20x Less Disk"`, `headline: "Shared Image Layers"`) + `glowing_fiber_optic` **Circular PiP (`LL`)** |
| **18** | 3:38–3:52 | "Docker uses a union filesystem called OverlayFS. Every instruction in your Dockerfile creates an immutable, read-only layer stacked like transparent sheets." | **Code Spotlight** (`FROM node:20-alpine  # Layer 1`, `COPY package.json . # Layer 2`, `RUN npm ci          # Layer 3`) + `velvet_chart_riser_ticks` |
| **19** | 3:52–4:05 | "When a container starts, Docker adds one razor-thin writable layer on top called the UpperDir. Reads fall through to the shared base; writes happen only in that top layer." | **Motion Card** (`code: ["UpperDir (Writable Container)", "LowerDir (Read-Only Image Layers)", "Merged   (Unified View)"]`) |
| **20** | 4:05–4:15 | "That copy-on-write trick is why rebuilding one line of app code takes seconds instead of re-downloading the entire OS." | **Comparison Bars** (`Clean Build: 48s` vs `Cached Layer: 1.4s`) + `teenage_eng_synth_confirm` |

---

### 4:15 – 5:00 | Act 5: Putting It Together & The Security Catch
| Beat | Time | Spoken Narration | Visual & Editing Direction |
|---|---|---|---|
| **21** | 4:15–4:30 | "So when you run `docker run`, Docker pulls the OverlayFS layers, creates isolated Namespaces, attaches cgroup limits, and executes your app directly on the host kernel." | **Motion Card** (`headline: "docker run Pipeline"`, `code: ["1. Mount OverlayFS", "2. Create Namespaces", "3. Attach cgroups", "4. execve(entrypoint)"]`) + `airy_harmonic_riser` |
| **22** | 4:30–4:45 | "There is one major trade-off: because every container shares the same host kernel, a kernel exploit inside an untrusted container is far more dangerous than inside a VM." | **B-Roll** (`cybersecurity_hacker_hoodie`) + `cpu_microchip` **Circular PiP (`LR`)** |
| **23** | 4:45–5:00 | "That is why cloud providers pair containers with micro-VMs like AWS Firecracker or sandboxes like gVisor—giving you container speed with virtual-machine boundaries." | **B-Roll** (`datacenter_server_racks`) + `warm_glass_fifth` |
