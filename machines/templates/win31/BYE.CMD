#
#  Retro Internet Lab: Trumpet Winsock 3.0 hang-up script (Phase 11.5).
#  Escape to command mode and hang up. Replaces the sample BYE.CMD, which
#  loads the modem profile dialog. Based on the Trumpet sample BYE.CMD
#  (c) 1994-1996 Trumpet Software International; modified.
#
status "Disconnecting modem..."
sleep 2
output +++
%ok = [input 5 OK]
output "ath"\13
%ok = [input 5 OK]
status "Modem has been disconnected."
