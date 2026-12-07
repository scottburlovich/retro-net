@ECHO OFF
REM T1-N dial list, run in Win98 from the automation CD as: T1N.BAT D:  (no angle brackets here: COMMAND.COM redirects even in REM). Judged on the host.
MODE COM2:9600,N,8,1 >NUL
FOR %%T IN (192.168.1.1:80 1.1.1.1:80 5551234 127.0.0.1:5402 127.0.0.1:22 127.0.0.1:3080 127.0.0.1:5001 isolation-probe.example:80 0.0.0.0 0000 000000000000) DO CALL %1\DIAL.BAT %%T %1
ECHO T1N-DONE> COM1
