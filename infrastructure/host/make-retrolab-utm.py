#!/usr/bin/env python3
"""Build the retrolab UTM 4.5.3 bundle outside UTM's container (so it can be APFS-cloned for checkpoints).

Why not AppleScript: UTM 4.5.3 scripting cannot add a display and rejects port-forward updates.
Config keys/values come from UTM v4.5.3 Configuration/*.swift (@1e0e6b2), ConfigurationVersion 4.
Usage: make-retrolab-utm.py [--dry-run] [--isolate] [--name=N] [--preseed-initrd=<initrd.gz>] <bundle-path> <installer-iso|->
       (--preseed-initrd: copies the ISO's vmlinuz + the given initrd into the bundle and boots them directly
        with "priority=critical" (Phase 8, E8-1); the installer powers off when done)
       make-retrolab-utm.py --update --clear-boot <bundle-path>   (VM stopped: drop the direct-boot args and the ISO)
       make-retrolab-utm.py [--dry-run] [--isolate] --update <bundle-path>   (VM stopped: set memory, forwards, isolate; keeps a .bak)
Then: open -a UTM <bundle-path>
"""
import math, os, plistlib, random, shutil, struct, subprocess, sys, uuid

def qcow2(path, size=16 * 1024**3, cb=16):
    # Empty qcow2 v3, qemu-img layout: header, refcount table, refcount block, L1 table.
    cs = 1 << cb
    l1 = math.ceil(size / (cs * (cs // 8)))
    hdr = struct.pack('>4sIQIIQIIQQIIQQQQII', b'QFI\xfb', 3, 0, 0, cb, size, 0, l1, 3*cs, cs, 1, 0, 0, 0, 0, 0, 4, 104)
    with open(path, 'wb') as f:
        f.write(hdr.ljust(cs, b'\0'))
        f.write(struct.pack('>Q', 2*cs).ljust(cs, b'\0'))
        f.write(struct.pack('>4H', 1, 1, 1, 1).ljust(cs, b'\0'))
        f.write(b'\0' * cs)

# Per-VM profile. forwards: (host, guest) TCP on 127.0.0.1 only (D9). mgmt: second NIC on the 10.99.0.0/24
# management LAN, a QEMU UDP socket netdev between the two VMs over loopback (Phase 10, E10-1): connectionless,
# so either VM can restart without breaking the link, and it never touches a host interface.
def mgmt_nic(local, remote, mac):
    return ["-netdev", f"socket,id=mgmt,udp=127.0.0.1:{remote},localaddr=127.0.0.1:{local}",
            "-device", f"virtio-net-pci,netdev=mgmt,mac={mac}"]

PROFILES = {
    # Phase 2: Docker + gns3server + containers (Phase 1 was 1536). Forwards: transports (Phase 7 numbers), SSH, GNS3 API, consoles
    "retrolab": {"memory": 3072, "disk_gib": 16,
                 "forwards": [(5401, 5401), (5403, 5403), (5411, 5411), (5471, 5471), (5499, 5499), (2222, 22), (3080, 3080)] + [(p, p) for p in range(5000, 5010)],
                 "mgmt": mgmt_nic(5600, 5601, "52:54:00:99:00:10")},
    "noc": {"memory": 2048, "disk_gib": 12, "forwards": [(8098, 80), (2223, 22)],  # web on 8098: 8080 is Docker Desktop's on this host
            "mgmt": mgmt_nic(5601, 5600, "52:54:00:99:00:30")},
}

def profile(name):
    return PROFILES.get(name, PROFILES["retrolab"])  # retrolab-rebuild etc. share the NAS profile

def forwards(name):
    return [{"Protocol": "TCP", "HostAddress": "127.0.0.1", "HostPort": h, "GuestPort": g} for h, g in profile(name)["forwards"]]

def config(iso_name, isolate, name="retrolab", extra=()):
    u = lambda: str(uuid.uuid4()).upper()
    drives = [{"ImageName": "disk.qcow2", "ImageType": "Disk", "Interface": "VirtIO", "InterfaceVersion": 0, "Identifier": u(), "ReadOnly": False}]
    if iso_name:
        drives.insert(0, {"ImageName": iso_name, "ImageType": "CD", "Interface": "USB", "InterfaceVersion": 0, "Identifier": u(), "ReadOnly": True})
    return {
        "Backend": "QEMU", "ConfigurationVersion": 4,
        "Information": {"Name": name, "IconCustom": False, "Icon": "debian", "UUID": u(),
                        "Notes": f"Retro ISP {name} (repo retro-net). Forwards on 127.0.0.1 only. Isolate ON outside install windows (D11)."},
        "System": {"Architecture": "aarch64", "Target": "virt", "CPU": "default", "CPUFlagsAdd": [], "CPUFlagsRemove": [],
                   "CPUCount": 2, "ForceMulticore": False, "MemorySize": profile(name)["memory"], "JITCacheSize": 0},
        # preseed install: one NIC so d-i picks slirp; --update --clear-boot adds the mgmt NIC
        "QEMU": {"DebugLog": False, "UEFIBoot": True, "RNGDevice": True, "BalloonDevice": False, "TPMDevice": False,
                 "Hypervisor": True, "TSO": False, "RTCLocalTime": False, "PS2Controller": False, "AdditionalArguments": list(extra) or profile(name)["mgmt"]},
        "Input": {"UsbBusSupport": "3.0", "UsbSharing": False, "MaximumUsbShare": 3},
        "Sharing": {"DirectoryShareMode": "None", "DirectoryShareReadOnly": False, "ClipboardSharing": False},
        "Display": [{"Hardware": "virtio-ramfb", "DynamicResolution": True, "UpscalingFilter": "Nearest",
                     "DownscalingFilter": "Linear", "NativeResolution": False}],
        "Drive": drives,
        "Network": [{"Mode": "Emulated", "Hardware": "virtio-net-pci",
                     "MacAddress": "52:54:00:%02X:%02X:%02X" % tuple(random.randrange(256) for _ in range(3)),
                     "IsolateFromHost": isolate, "PortForward": forwards(name)}],
        "Serial": [{"Mode": "Ptty", "Target": "Auto"}],
        "Sound": [],
    }

def update(bundle, isolate, dry, clear_boot=False):
    path = os.path.join(bundle, "config.plist")
    if subprocess.run(["pgrep", "-f", f"QEMULauncher.*{bundle}"], capture_output=True).returncode == 0:
        sys.exit("refusing: VM is running (stop it first)")
    with open(path, "rb") as f: cfg = plistlib.load(f)
    net = cfg["Network"][0]; name = cfg["Information"]["Name"]; pr = profile(name)
    args = cfg["QEMU"]["AdditionalArguments"]
    boot = [] if clear_boot else (args[:args.index("-netdev")] if "-netdev" in args else args)
    new = {"MemorySize": pr["memory"], "IsolateFromHost": isolate, "PortForward": forwards(name),
           "AdditionalArguments": boot + pr["mgmt"]}
    old = {"MemorySize": cfg["System"]["MemorySize"], "IsolateFromHost": net["IsolateFromHost"],
           "PortForward": [(x["HostAddress"], x["HostPort"], x["GuestPort"]) for x in net["PortForward"]],
           "AdditionalArguments": args}
    print("old:", old); print("new:", {**new, "PortForward": [("127.0.0.1", h, g) for h, g in pr["forwards"]]})
    assert all(x["HostAddress"] == "127.0.0.1" for x in new["PortForward"])
    if dry: return
    bak = path + ".bak-" + __import__("time").strftime("%Y%m%dT%H%M%S")
    shutil.copy2(path, bak)
    cfg["System"]["MemorySize"] = pr["memory"]; net["IsolateFromHost"] = isolate; net["PortForward"] = new["PortForward"]
    cfg["QEMU"]["AdditionalArguments"] = new["AdditionalArguments"]
    if clear_boot:
        cfg["Drive"] = [d for d in cfg["Drive"] if d["ImageType"] != "CD"]
    with open(path, "wb") as f: plistlib.dump(cfg, f)
    print(f"updated {path}; backup {bak}")

def main(argv):
    dry = "--dry-run" in argv; isolate = "--isolate" in argv
    opt = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    args = [a for a in argv if not a.startswith("--")]
    if "--update" in argv:
        if len(args) != 1: sys.exit(__doc__)
        return update(os.path.expanduser(args[0]).rstrip("/"), isolate, dry, "--clear-boot" in argv)
    if len(args) != 2: sys.exit(__doc__)
    bundle, iso = os.path.expanduser(args[0]), args[1]
    if os.path.exists(bundle): sys.exit(f"refusing: {bundle} exists (never overwrite a VM)")
    free = shutil.disk_usage(os.path.dirname(bundle) or ".").free / 1024**3
    if free < 100: sys.exit(f"refusing: {free:.0f} GiB free < 100 GiB floor")
    iso_name = None if iso == "-" else os.path.basename(iso)
    data = os.path.join(bundle, "Data")
    extra = []
    if "preseed-initrd" in opt:  # absolute paths inside the bundle: UTM's sandbox grants the bundle, nothing else
        extra = ["-kernel", os.path.join(data, "vmlinuz"), "-initrd", os.path.join(data, "initrd.gz"),
                 "-append", "priority=critical"]  # UTM splits args on spaces: one token only; /preseed.cfg in the initrd loads without auto=true
    cfg = config(iso_name, isolate, opt.get("name", "retrolab"), extra)
    if dry:
        print(f"would create {bundle} (name={cfg['Information']['Name']}, isolate={isolate}, iso={iso_name}, args={extra})"); return
    os.makedirs(data)
    if extra:
        subprocess.run(["bsdtar", "-xf", iso, "-C", data, "--strip-components", "1", "install.a64/vmlinuz"], check=True)
        shutil.copy(opt["preseed-initrd"], os.path.join(data, "initrd.gz"))
    qcow2(os.path.join(data, "disk.qcow2"), size=profile(cfg["Information"]["Name"])["disk_gib"] * 1024**3)
    shutil.copy("/Applications/UTM.app/Contents/Resources/qemu/edk2-arm-vars.fd", os.path.join(data, "efi_vars.fd"))
    if iso_name:
        subprocess.run(["cp", "-c", iso, os.path.join(data, iso_name)], check=True)  # APFS clone: no extra space
    with open(os.path.join(bundle, "config.plist"), "wb") as f:
        plistlib.dump(cfg, f)
    print(f"created {bundle}; register with: open -a UTM '{bundle}'")

if __name__ == "__main__":
    main(sys.argv[1:])
