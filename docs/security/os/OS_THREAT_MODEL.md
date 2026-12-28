# SZM Engineering OS — threat model

Companion to [OS_SECURITY_ARCHITECTURE.md](OS_SECURITY_ARCHITECTURE.md).

## Assets on the OS

| Asset | Impact if compromised |
| --- | --- |
| Boot chain (firmware, kernel, initramfs) | total loss of system integrity |
| System image integrity | persistence, backdoored tools |
| User project data (CAD, simulation, IP) | confidentiality and integrity loss |
| Signing keys for OS/app packages | malicious updates to all users |
| Update metadata | rollback attacks, withheld security fixes |
| Local model weights and datasets | poisoned inference, licence exposure |
| Credentials stored on the device | downstream compromise of GitHub/cloud |
| Recovery keys | permanent data loss if lost, total exposure if leaked |

## Adversaries and scenarios

| Scenario | Control | Residual risk |
| --- | --- | --- |
| Evil-maid modifies disk while device is off | Secure Boot + signed initramfs + LUKS with TPM PCR binding | physical attacks on firmware remain possible |
| Malicious application reads project files | Flatpak portals, per-app filesystem permissions | a user granting broad access defeats it |
| Compromised model service reaches the host | loopback-only AI service, sandboxed app, no host filesystem | kernel/driver bugs |
| Malicious update served to the device | signed images + TUF metadata with rollback/freeze protection | signing key compromise |
| Rollback to a vulnerable image | metadata version monotonicity, image rollback only within a trusted window | attack on the bootloader's rollback counter |
| Stolen laptop | disk encryption, TPM-bound key, secure boot | cold-boot and DMA attacks; mitigate with IOMMU enabled |
| Plugin runs arbitrary code | plugins are separate sandboxed packages with declared permissions; unreviewed plugins refused | user-installed unsigned packages (documented as unsupported) |
| Supply-chain compromise of an app dependency | same repo gate as this project + Flatpak build isolation | upstream packages outside our control |
| Lost recovery phrase | none — data is unrecoverable | documented; user must store the phrase offline |

## Security invariants

1. The system partitions are never writable at runtime.
2. Every executable that runs by default is covered by a signature the device
   trusts.
3. No privileged service listens on a non-loopback interface by default.
4. Project data is never required for the system to boot or recover.
5. An update either completes and verifies, or the previous image remains
   bootable.
6. A failed verification never degrades into "install anyway" without an explicit,
   logged owner override.

## Out of scope

Nation-state hardware implants, firmware-level persistence below UEFI, and
side-channel extraction from a running unlocked machine.
