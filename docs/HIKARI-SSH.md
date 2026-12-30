# HIKARI ./SSH

**HIKARI ./SSH** is an interactive SSH connection manager for Termux. It keeps several OpenWrt, Linux router, VPS and
other SSH servers in one terminal menu.

- **Script:** `hikari-ssh.sh`
- **Version:** `2.1.0`
- **Target platform:** Android + Termux
- **Dependencies:** Bash and OpenSSH (`ssh`, `ssh-keygen`)

## Features

| Menu | What it does |
|---|---|
| Add host | Add an SSH profile and optionally create an ED25519 key |
| Edit host | Change the alias, address, port, username and key settings |
| Connect | Pick a host by number and open an interactive SSH session |
| Delete host | Remove a profile; deleting the local key needs a separate confirmation |
| List hosts | Show all saved profiles |
| Install / verify SSH key | Install the public key on OpenWrt and test key-only authentication |
| Test connection | Test the SSH login and show board information when `ubus` is available |
| Show config locations | Show where the configuration and profile database are |

## Installation

Make sure your Termux comes from a trusted distribution source. Update the packages and install OpenSSH:

```bash
pkg update && pkg upgrade -y
pkg install bash openssh -y
```

Save `hikari-ssh.sh` somewhere easy to reach, such as `$HOME`, then run:

```bash
chmod +x ~/hikari-ssh.sh
bash ~/hikari-ssh.sh
```

The script relies on Bash. **Do not run it with `sh hikari-ssh.sh`**, because `sh` does not support the Bash syntax it
uses.

## First use

1. Run `bash ~/hikari-ssh.sh`.
2. Choose **1) Add host**.
3. Enter an alias, IP address or hostname, SSH port and username. The alias only identifies the profile; in Edit,
   Connect, Delete, Key Setup and Test you pick a host by its number in the list.
4. Choose whether to create or reuse an ED25519 key. The key may have a passphrase.
5. Choose **3) Connect** for the first login and verify the host fingerprint.
6. After a successful password login, choose **6) Install / verify SSH key** to install the public key.
7. Choose **7) Test connection**.

Example profile:

```text
Alias    : NEXTER
Host     : 192.168.3.1
Port     : 22
Username : root
```

Once saved, choose **Connect** and enter the number in front of the `NEXTER` profile (for example `1`). You do not need
to type the alias again.

## Picking a host by number

Every menu that asks for a host (Edit, Connect, Delete, Install / verify SSH key and Test connection) shows a numbered
list. Enter the number, not the alias. The alias is still used internally in the database and SSH config. Numbers
follow the order of the saved profiles and can change after a profile is deleted.

## Data locations

```text
~/.config/hikari-ssh/
└── hosts.tsv          # SSH profile database

~/.ssh/
├── hikari_config      # generated SSH config
├── id_ed25519_ALIAS   # private key (if created)
└── id_ed25519_ALIAS.pub
```

`hikari_config` is regenerated from the profile database, so do not edit it by hand: changes can be overwritten.
`hosts.tsv` and the SSH configuration are permission-restricted to the Termux account.

## Security notes

- The private key is never sent to the router. Only the `.pub` file is installed.
- Verify the host fingerprint on the first connection. Do not accept it until you are sure of the device.
- Key-only login depends on the SSH server configuration. On OpenWrt the script tries to add the public key to
  `/etc/dropbear/authorized_keys`; support and location depend on the device's Dropbear build and configuration.
- If installing the key fails, password login keeps working as long as the server allows it.
- Deleting a profile does not delete its key automatically. You are asked to confirm first.
- The script does not change the router's firewall, SSH port or Dropbear service.
- Use it only on devices and servers you are authorized to administer.

## Troubleshooting

### `bash: ... [[ : not found` or a similar syntax error

Run the script with Bash, not `sh`:

```bash
bash ~/hikari-ssh.sh
```

### Connection refused or timeout

Check that the phone and router can reach each other, the address and port are correct, SSH/Dropbear is running and
the firewall allows connections from your network.

### Permission denied (publickey,password)

Check the password, make sure the public key is installed where the server expects it and public key authentication
is allowed. Once password login works, run **Install / verify SSH key** again.

### Show the SSH configuration

```bash
cat ~/.ssh/hikari_config
```

### Test SSH manually

```bash
ssh -F ~/.ssh/hikari_config NEXTER
```

## Limitations of version 2.1.0

- Profiles are stored locally in Termux; there is no sync between devices.
- There is no SFTP file browser or built-in terminal multiplexer.
- Testing covered syntax and simulated local flows; successful authentication still depends on the target router's
  configuration and network.

## License

Use, modify and distribute as needed. If you republish it, keep the HIKARI ./SSH attribution and document your changes.
