# NewGame Modpack Server on Used Phone

We use HTC U11 to run our server, the detail specification:

- CPU: Qualcomm Snapdragon 835 (10 nm) Octa-core (4x2.45 GHz Kryo & 4x1.9 GHz Kryo)
- GPU: Adreno 540
- 4 GB RAM
- 64 GB Storage

## 1. Boot a headless Linux

### 1.1 Run Linux on the HTC U11 from a Mac

The Mac sends the Linux image over USB. Linux runs in the phone’s RAM, and you use it through Terminal on the Mac. When you finish, restart the phone to return to Android. Files you create during the Linux session are lost when it ends.

**1. Connect the phone.** Start Android, turn on USB debugging, and connect the U11 to the Mac with a USB data cable. If the phone asks for permission, tap **Allow**. On the Mac, you need `adb`, `fastboot`, and `screen`. You can get the first two tools from [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools#downloads).

Open Terminal in the folder that contains this README. Run these two commands.

```sh
cd linux
adb -d shell getprop ro.product.device
adb -d shell getprop ro.boot.flash.locked
```

Continue if the first command prints `htc_ocndugl` and the second prints `0`. These values identify the tested HTC U11 model and confirm that its bootloader is unlocked.

**2. Boot Linux.** Check the image before starting Linux.

```sh
echo '21e3862142f12ec2348c6220af9ad6bcf26b54bde7ba907e7f05085b8eaa523d  linux/u11-linux-console.img' | shasum -a 256 -c -
```

**Or**

You can build the image file by using `build.py`.

```sh
python3 build.py \
    --init init-console \
    --output u11-linux-console.img
```

When the check prints `OK`, run `adb -d reboot bootloader`. Wait for the bootloader menu on the phone. Run `fastboot devices` and check that only the U11 is listed. Then run this command on the Mac.


```sh
fastboot getvar boot-mode
```

When you see `boot-mode: FASTBOOT`, start Linux.

```sh
fastboot boot linux/u11-linux-console.img
```

**3. Open the Linux shell.** After Fastboot shows `Booting` and `OKAY`, wait about **one minute**. The phone may still show the HTC logo. Open the USB shell from the Mac.

```sh
screen /dev/cu.usbmodemU11LAB02* 115200
```

If Terminal says `no matches found`, wait a few seconds and try again. When Screen opens, press **Return**. At the `u11-linux#` prompt, type `uname -r` or `uname -a`. The phone should print `4.4.145-perf-g4cae36a`. In an earlier test, Linux used **265.9 MB of RAM** after about one minute. [View the test results](reports/console-report.txt).

**Note that**: 
- Do not run infinite loop on console to avoid cannot out loops by Control + C. Our SIG* is currently has some bugs that could conflict with booting process. Check `grep -E '^(SigBlk|SigIgn|SigCgt):' /proc/$$/status` for more information. 
- The Linux by default only run in 900 seconds (15 mins). We are currently developing to try make it run within unlimited time. Try:

```sh
/bin/busybox touch /tmp/keep-running
```

To check up time current:

```sh
awk '{printf "Uptime: %dh %dm %ds\n", $1/3600, ($1%3600)/60, $1%60}' /proc/uptime
```

Check Memory:

```sh
grep -E '^(MemTotal|MemFree|MemAvailable|Cached|SwapTotal|SwapFree):' /proc/meminfo

awk '
/^MemTotal:/ {t=$2}
/^MemAvailable:/ {a=$2}
END {
    printf "Total:     %.2f MB\n", t*1024/1000000
    printf "Used:      %.2f MB\n", (t-a)*1024/1000000
    printf "Available: %.2f MB\n", a*1024/1000000
    printf "Usage:     %.2f%%\n", (t-a)*100/t
}' /proc/meminfo
```

Check Potential Kernel Errors:

```sh
dmesg | grep -iE 'error|fail|panic|warning|timeout|fault|watchdog|oom|thermal'

dmesg | grep -iE 'kernel panic|unable to handle|oops|segfault|watchdog|out of memory|call trace|hung task'

dmesg | grep -iE 'out of memory|oom|killed process'
```

Check CPU:

```sh
cat /proc/cpuinfo
cat /proc/loadavg
/bin/busybox top -b -n 1
```

Check Temperature:

```sh
for z in /sys/class/thermal/thermal_zone*; do
    echo "$(cat "$z/type"): $(cat "$z/temp")"
done
```

Check Battery Information:

```sh
cat /sys/class/power_supply/battery/uevent
```

Check Running Process:

```sh
ps
cat /proc/1/status
cat /proc/mounts
```

**4. Return to Android.** To end the Linux session, type `reboot -f` at the `u11-linux#` prompt. The USB shell closes. Once Android starts, run this command on the Mac.

```sh
adb -d shell getprop sys.boot_completed
```

A result of `1` means Android has finished starting.

### 1.2 Backup & Recovery

Git skips the `backups/` folder. After cloning the repo, create it on your Mac. Keep your personal files and HTC unlock key there. **Back up your files before unlocking. The HTC unlock erases the phone.**

#### 1. Back up your files while Android works

1. Start Android, unlock the screen, and allow USB debugging on the Mac. Open Terminal in the project root.
2. Run the commands below in the same Terminal window. They create a dated folder, save the Android build number, and copy the files in shared storage, including photos and downloads.

   ```sh
   snapshot="backups/device/$(date +%Y%m%d-%H%M%S)"
   mkdir -p "$snapshot/shared" backups/firmware
   adb -d shell getprop ro.build.fingerprint > "$snapshot/android-build.txt"
   adb -d pull /sdcard/. "$snapshot/shared/"
   ```
3. Check the copy on the Mac. Open a few photos or documents from the dated folder. If ADB reports a failed transfer, check which files are missing before you unlock or reset the phone.
4. Use Android’s backup settings and each app’s export option for contacts, messages, and private app data you want to keep. The USB copy covers shared files only. We have not made a full system backup from this handset.

#### 2. Identify the phone and download the recovery files

1. With Android running, enter HTC Download Mode. Read the model ID (MID), customer ID (CID), and firmware version. Write these values in your dated backup folder. Then return to Android.

   ```sh
   adb -d reboot download
   fastboot getvar mid
   fastboot getvar cid
   fastboot getvar version-main
   fastboot reboot
   ```
2. Save the package for your model, region, and firmware in `backups/firmware/`. The links below are community archive copies. The tested U11 is `htc_ocndugl`, MID `2PZC30000`, with software `3.31.401.1`. The European ZIP matches its software and radio versions, but its internal build differs. **We have not tested a firmware restore on this phone.** India/SEA and Taiwan are for their own variants. If you cannot confirm a match, stop before installation.

   | Region and download                                                                      | File type                        | SHA-256 of our saved file                                            |
   | ---------------------------------------------------------------------------------------- | -------------------------------- | -------------------------------------------------------------------- |
   | [Europe 3.31.401.1 R1](https://androidfilehost.com/?fid=1899786940962614959)              | HTC update ZIP                   | `0b9a450827344273e29ac7e13402e3a3d7e548a8b1d329dc5a9ad425c769625d` |
   | [India / Southeast Asia 3.35.400.1](https://androidfilehost.com/?fid=4349826312261606178) | HTC update ZIP                   | `4cb6dfb97a80ef3e475cc48bf791bc4c4bb086a788382b287b737909e548b667` |
   | [Taiwan 3.22.709.3](https://androidfilehost.com/?fid=6006931924117914459)                 | Windows ROM Update Utility (EXE) | `b5078e2143d8113b8ac3a27a899fcee9f0cf3b5ec286d79b626bb34da4cecafe` |
3. On the Mac, type `shasum -a 256`, add a space, drag the downloaded file into Terminal, and press Return. Compare the result with its row above. A match confirms you have the same file we saved. The phone’s model, region, and version still determine whether it can install it.

The separate European boot image in our local backup came from another U11. If you need that file for comparison, extract `boot.emmc.win` from the [original European 3.31.401.1 backup](https://androidfilehost.com/?fid=1899786940962599141).

#### 3. Get an unlock key for a locked U11

Skip this part if section 1.1 already shows `ro.boot.flash.locked` as `0`. The Linux test worked with HTC security set to **S-ON**.

1. Once you have checked your backup, turn on **OEM unlocking** and **USB debugging** in Android’s Developer options.
2. Sign in to HTCdev and start the unlock process for your device. On the U11, use Download Mode to request the token. [Official HTC bootloader unlock page](https://www.htcdev.com/bootloader/)

   ```sh
   adb -d reboot download
   fastboot oem get_identifier_token
   ```
3. Copy the token block as HTCdev shows it and submit it on the site. HTC emails a key for that phone. Save the attachment as `backups/device/Unlock_code.bin`. Keep the key and token private.
4. **The next step erases the phone when you confirm on its screen.** With the same U11 in Download Mode, run the command below. Read the prompt, then use the volume and Power buttons to confirm the unlock.

   ```sh
   fastboot flash unlocktoken backups/device/Unlock_code.bin
   ```
5. Finish Android setup, enable USB debugging again, and allow the Mac. Run `adb -d shell getprop ro.boot.flash.locked`. A result of `0` confirms the unlock.

#### 4. Recover Android and restore your files

1. **After a Linux test**, run `reboot -f` in the Linux shell. If the phone is at the Fastboot menu, select **Reboot** with the Power button. We verified that a normal reboot brings this U11 back to Android.
2. **If Android keeps restarting**, follow HTC’s U11 recovery steps. A factory reset erases local data. Check your saved files and make sure you know the Google account and password previously used on the phone before choosing that option. [HTC U11 recovery guide](https://www.htc.com/ca/support/htc-u11/faq/what-can-i-do-if-my-phone-keeps-rebooting.html)
3. **If Android still needs a firmware reinstall**, use a signed package confirmed for your handset. Charge the phone first. A reinstall can erase its storage. Choose the instructions for the file type you downloaded.

   - **HTC update ZIP:** Keep the ZIP closed. Copy it to the top level of a supported microSD card and name the copy `2PZCIMG.zip`. With the phone off and the card inserted, hold **Volume Down + Power** to enter Download Mode. Read the update prompt. Confirm only if the package matches the handset. Let the update finish, follow the restart prompt, then remove the update file from the card. If HTC reports a model, version, or signature error, stop and record the error. [U11 microSD restore guide](https://forum.tuttoandroid.net/threads/htc-u11-come-tornare-alla-rom-full-stock.57127/)
   - **Windows EXE:** Use a Windows PC with HTC USB drivers. Connect the matching U11, run its ROM Update Utility, and follow the wizard. Keep it connected until the wizard finishes. HTC’s US page explains the wizard for a different U11 variant. Use the download for your own region. [HTC’s ROM Update Utility instructions](https://www.htc.com/us/support/news-htc-u11.html)
4. **Restore your data.** During Android setup, sign in to the same Google account and select your saved Android backup if offered. To copy photos back, enable USB debugging, allow the Mac, and run the example below from the project root. Replace `YOUR-BACKUP` with your dated folder name. Repeat for other folders you saved, such as `Download`. Open a restored file on the phone to check it.

   ```sh
   adb -d push backups/device/YOUR-BACKUP/shared/DCIM /sdcard/
   ```
