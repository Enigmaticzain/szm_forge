# SZM Engineering OS — implementation requirements

Requirements for whoever builds the OS deliverable. Each item is verifiable.

## R1 Verified boot

- R1.1 UEFI Secure Boot enabled; kernel + initramfs signed; keys documented.
- R1.2 Unsigned kernel module loading disabled (or explicitly allowed with a
  documented list).
- R1.3 Boot measurement (TPM PCR) recorded and usable for key binding.

## R2 Immutable system + integrity

- R2.1 Root filesystem read-only at runtime; changes require a new image.
- R2.2 dm-verity/fs-verity enabled with a signed root hash.
- R2.3 `/etc` handled via the image's supported override mechanism, not ad-hoc
  edits.

## R3 Atomic update + rollback

- R3.1 Update applies atomically; power loss leaves a bootable system.
- R3.2 Previous image retained and bootable; automatic fallback after repeated
  failed boots.
- R3.3 Update metadata signed, with version monotonicity, expiry and rollback
  protection.
- R3.4 Emergency security update channel exists and is documented.

## R4 Encryption and separation

- R4.1 `/var` and `/home` encrypted (LUKS2); recovery phrase stored offline.
- R4.2 Project data separated from system and application data.
- R4.3 Projects exportable and re-importable on a different machine without the
  system image.

## R5 Application sandboxing

- R5.1 Forge and AI applications ship as sandboxed packages with explicit
  permissions.
- R5.2 CAD app: no network, project-directory access only via portals.
- R5.3 AI app: `localhost` networking only; no host filesystem access.
- R5.4 Plugins are separate packages with declared permissions; unreviewed plugins
  are refused.

## R6 Privileged services

- R6.1 Services run as user services with `NoNewPrivileges`, `PrivateTmp`,
  `ProtectSystem=strict`, `ProtectHome=read-only`, seccomp profile.
- R6.2 Services bind `127.0.0.1`; any non-loopback bind requires an explicit
  configuration and a warning in the UI.
- R6.3 Origin allowlists enforced (same rules as
  [../LOCAL_SERVICE_SECURITY.md](../LOCAL_SERVICE_SECURITY.md)).

## R7 Package verification

- R7.1 Application packages verified against the SZM signing key at install.
- R7.2 No `--no-gpg-verify`, no unsigned sideloading in the default UI.
- R7.3 A tampered package is rejected with a clear message and no partial install.

## R8 Recovery

- R8.1 Offline recovery image can roll back, export projects and restore keys.
- R8.2 Recovery drill documented and executed before first release.
- R8.3 A failed update can be reversed without reinstalling the OS.

## R9 Verification artefacts

- R9.1 Signed image hashes and package manifests published per release.
- R9.2 Installation guide verifies hashes before first boot.
- R9.3 Rollback procedure included in the user documentation.

## R10 Constraints

- R10.1 Do not modify firmware, partition tables, Secure Boot enrollment or
  encryption keys on a user's existing machine during prototyping.
- R10.2 Prototype in an isolated VM; treat VM images as disposable.
- R10.3 Engineering-tool compatibility (OpenCascade/CadQuery, Python scientific
  stack, GPU drivers) is a release blocker, not an afterthought.
