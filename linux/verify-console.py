import glob, os, select, sys, termios, tty, time

until=time.monotonic()+100
while not (ports:=glob.glob('/dev/cu.usbmodemU11LAB02*')):
    if time.monotonic()>=until:
        sys.exit('The U11 USB serial port did not appear in time.')
    time.sleep(1)
fd=os.open(ports[0], os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK)
saved=termios.tcgetattr(fd)
try:
    tty.setraw(fd)
    cmd="""printf 'U11_%s\\n' START; uname -r; cat /proc/uptime; echo PID1; /bin/busybox tr '\\000' ' ' </proc/1/cmdline; echo; echo PROCESSES; for p in /proc/[0-9]*/cmdline; do if read -r -d '' arg < "$p"; then echo "$p $arg"; fi; done; echo MOUNTS; cat /proc/mounts; echo IDLE; cat /tmp/idle-meminfo; echo LIVE; grep -E '^(MemTotal|MemAvailable):' /proc/meminfo; printf 'U11_%s\\n' END"""
    buf=b''
    for attempt in range(5):
        os.write(fd,b'\n'+cmd.encode()+b'\n')
        end=time.monotonic()+4
        while time.monotonic()<end and b'U11_END' not in buf:
            if select.select([fd],[],[],0.5)[0]:
                buf+=os.read(fd,32768)
        if b'U11_START' in buf and b'U11_END' in buf: break
    else: sys.exit('No shell markers received. '+repr(buf[-350:]))
    result=buf.split(b'U11_START',1)[1].split(b'U11_END',1)[0].replace(b'\r',b'').decode(errors='replace').strip()
    print(result,flush=True)
finally:
    termios.tcsetattr(fd,termios.TCSANOW,saved)
    os.close(fd)
