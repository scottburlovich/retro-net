@ECHO OFF
REM RunOnce after Win98 setup (Phase 8): modem on COM2 + RetroNet DUN entry, then report on COM1
MODE COM1:115200,N,8,1 >NUL
REGEDIT /S C:\RETRO\MODEM.REG
REGEDIT /S C:\RETRO\DUN.REG
ECHO RETRO-DONE> COM1
