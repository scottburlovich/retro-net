#
#  Retro Internet Lab: Trumpet Winsock 3.0 login script (Phase 11.5).
#  Dials the ISP1 modem bank; PPP with MD5-CHAP starts straight after CONNECT
#  (no text login on the NAS). Credentials are ppp-username/ppp-password in
#  TRUMPWSK.INI. Based on the Trumpet sample LOGIN.CMD (c) 1996 Trumpet
#  Software International; the dial and login parts are modified.
#
output \13
%n = [input 1 \n]
status "Initializing modem..."
output "atz"\13
%x = matchinput(10,"OK","ERROR")
if %x <> 1
  message "Modem is not responding."
  abort
end
status "Dialling @NUMBER@..."
output "atdt@NUMBER@"\13
%which = matchinput(90,"CONNECT","BUSY","NO DIALTONE","NO CARRIER")
if %which <> 1
  message "Dial failed - check the line."
  abort
end
input 10 \n
display "Connected. PPP mode selected. Will try to negotiate IP address."\n
status "PPP mode selected.  Will try to negotiate IP address."
sleep 1
