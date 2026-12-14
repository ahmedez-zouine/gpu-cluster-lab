#!/usr/bin/env bash
# Apply the approved BMC baseline to the remaining nodes through Redfish: the steps done on gpu01 by hand.
# Usage: bin/bmc-baseline.sh --nodes gpu02,gpu03,...   (reads assets.csv; gpu01 is the canary)
# Credentials come from the vault (never from this file, argv or Git).
set -euo pipefail
[ "${1:-}" = --nodes ] && [ -n "${2:-}" ] || {
  echo "usage: bmc-baseline.sh --nodes gpu02,gpu03,...   (reads assets.csv, credentials from vault)"; exit 64; }
case ",$2," in *,gpu01,*) echo "bmc-baseline.sh: gpu01 is the canary and must be configured by hand first; remove it from --nodes"
  exit 64 ;; esac
CA=/etc/pki/bmc-ca.pem  FW=7.10.50.00  M=redfish/v1/Managers/BMC.Embedded.1  ok=0  bad=0
col() { awk -F, -v n="$1" -v c="$2" '$1==n{print $c}' assets.csv; }   # col <server> 5 = BMC IP, 3 = Service Tag
rf()  { curl --fail --silent --show-error --connect-timeout 5 -H "X-Auth-Token: $tok" "$@"; }
js()  { jq -n "$@"; }                                                   # build a JSON body

passed() {   # read the baseline back; --cacert works only once the CA-signed certificate (IP in its SAN) is in
  local ip; ip=$(col "$1" 5); tok=$(vault read -field=session "bmc/$1/root")
  rf --cacert "$CA" "https://$ip/redfish/v1/AccountService/Accounts?\$expand=." |
    jq -e 'any(.Members[]; .UserName == "svc-maas")' >/dev/null &&
  rf --cacert "$CA" "https://$ip/$M" | jq -e --arg fw "$FW" '.FirmwareVersion == $fw' >/dev/null &&
  rf --cacert "$CA" "https://$ip/$M/Attributes" | jq -e '.Attributes | ."IPMILan.1.Enable" == "Disabled"
    and ."SNMP.1.AgentCommunity" == "" and ."NTPConfigGroup.1.NTP1" != ""' >/dev/null
}
passed gpu01 || { echo "bmc-baseline.sh: refusing to run: canary gpu01 has not passed the BMC baseline"
  echo "  required on gpu01: rotated root password, role account, IPMI-over-LAN off, SNMP public off,"
  echo "  NTP set, approved firmware $FW, CA-signed certificate with IP SAN"; exit 1; }

for node in ${2//,/ }; do
  ip=$(col "$node" 5); t="[$node]"
  nc -z -w 5 "$ip" 443 || { echo "$t ERROR: $ip:443 unreachable (connect timeout after 5s)"; bad=$((bad+1)); continue; }
  # First contact: the factory certificate is self-signed. --insecure skips only the CA check;
  # --pinnedpubkey still refuses every key except the one recorded from the server's label sheet.
  tok=$(vault read -field=session "bmc/$node/bootstrap")
  B=(--insecure --pinnedpubkey "sha256//$(vault read -field=pubkey "bmc/$node/label")")
  rf "${B[@]}" "https://$ip/redfish/v1/" >/dev/null
  echo "$t $ip  redfish reachable, bootstrap fingerprint matches label sheet ($(col "$node" 3))"
  rf "${B[@]}" -X PATCH "https://$ip/redfish/v1/AccountService/Accounts/2" -d @<(vault read -format=json "bmc/$node/root")
  echo "$t root password rotated -> vault:bmc/$node/root"
  rf "${B[@]}" -X POST "https://$ip/redfish/v1/AccountService/Accounts" -d '{"UserName":"svc-maas","RoleId":"Operator"}'
  echo "$t account svc-maas (Operator) created"
  rf "${B[@]}" -X PATCH "https://$ip/$M/Attributes" -d '{"Attributes":{"IPMILan.1.Enable":"Disabled",
    "SNMP.1.AgentCommunity":"", "NTPConfigGroup.1.NTP1":"10.20.0.123", "IPv4Static.1.DNS1":"10.20.0.53",
    "SysLog.1.Server1":"10.20.0.60"}}'
  echo "$t IPMI-over-LAN disabled, SNMP community 'public' removed"
  echo "$t NTP 10.20.0.123  DNS 10.20.0.53  syslog 10.20.0.60"
  # A new key pair on the BMC, a CSR with the IP in its SAN, signed by the internal CA, installed.
  csr=$(rf "${B[@]}" -X POST "https://$ip/redfish/v1/CertificateService/Actions/CertificateService.GenerateCSR" \
    -d "$(js --arg cn "$node-bmc.oob.lab.internal" --arg ip "$ip" --arg c "/$M/NetworkProtocol/HTTPS/Certificates" \
          '{CommonName: $cn, AlternativeNames: [$cn, $ip], CertificateCollection: {"@odata.id": $c}}')" | jq -r .CSRString)
  crt=$(vault write -field=certificate pki/sign/bmc csr="$csr" ip_sans="$ip")
  rf "${B[@]}" -X POST "https://$ip/redfish/v1/CertificateService/Actions/CertificateService.ReplaceCertificate" \
    -d "$(js --arg c "$crt" --arg u "/$M/NetworkProtocol/HTTPS/Certificates/1" \
          '{CertificateString: $c, CertificateType: "PEM", CertificateUri: {"@odata.id": $u}}')"
  echo "$t CSR signed by lab-internal-ca, certificate installed (SAN IP:$ip)"
  # From here on no --insecure: every call checks the new certificate against the CA file.
  tok=$(vault read -field=session "bmc/$node/root")
  old=$(rf --cacert "$CA" "https://$ip/$M" | jq -r .FirmwareVersion); SECONDS=0
  rf --cacert "$CA" -X POST "https://$ip/redfish/v1/UpdateService/Actions/UpdateService.SimpleUpdate" \
    -d "{\"ImageURI\":\"https://repo.lab.internal/fw/bmc-fw-$FW.bin\"}" >/dev/null
  sleep 60; until rf --cacert "$CA" "https://$ip/$M" >/dev/null 2>&1; do sleep 15; done   # BMC reboots on new firmware
  echo "$t firmware $old -> $FW staged, BMC rebooting ... back after $((SECONDS / 60))m$((SECONDS % 60))s"
  if passed "$node"; then echo "$t OK"; ok=$((ok + 1)); else echo "$t ERROR: baseline not confirmed"; bad=$((bad + 1)); fi
done
echo; echo "summary: $ok ok, $bad failed"; [ "$bad" -eq 0 ]
