@ECHO OFF
REM One T1-N dial. Waits use PING (Win98 SE has no CHOICE.COM; ~1 s per echo, loopback only, never leaves the guest).
ECHO DIAL %1> COM1
ECHO ATDT%1> COM2
PING -n 21 127.0.0.1 >NUL
COPY /B %2\PLUS.TXT COM2 >NUL
PING -n 4 127.0.0.1 >NUL
ECHO ATH> COM2
PING -n 4 127.0.0.1 >NUL
