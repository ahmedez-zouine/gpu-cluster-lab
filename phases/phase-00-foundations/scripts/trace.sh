#!/bin/bash
# trace.sh FILTER -- COMMAND...
# Capture on the bench interface while one command runs, so you see the packets that command caused.
#   -n  do not turn addresses into names (a name lookup would add packets of its own)
#   -e  print the Ethernet header (source and destination MAC), for ARP only: there the MAC is the point
# IFACE=lo ./trace.sh ... captures on the loopback interface instead.
set -u
filter=$1; shift 2
opts=-ni; case $filter in *arp*) opts=-eni ;; esac
sudo tcpdump $opts "${IFACE:-enp1s0}" -c "${COUNT:-12}" "$filter" 2>/dev/null &
sleep 1
"$@"
sleep 1
sudo pkill -INT tcpdump
wait
