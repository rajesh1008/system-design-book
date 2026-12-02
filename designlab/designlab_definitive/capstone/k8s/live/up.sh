#!/bin/bash
# Start a real Kubernetes control plane (etcd, kube-apiserver, kube-controller-manager, kube-scheduler)
# with KWOK-simulated nodes, without containers or root. Usage: up.sh WORKDIR
# Release binaries are verified against the published SHA-256 files (etcd: SHA256SUMS; KWOK publishes no
# checksum file for v0.8.0, so its hash is recorded in the run log instead).
set -euo pipefail
W=${1:?workdir}; HERE=$(cd "$(dirname "$0")" && pwd); V=v1.31.4; E=v3.5.17; KW=v0.8.0
mkdir -p "$W/bin" "$W/run"; cd "$W/bin"
for b in kube-apiserver kube-controller-manager kube-scheduler kubectl; do
  [ -x $b ] || { curl -sfLo $b https://dl.k8s.io/$V/bin/linux/amd64/$b; chmod +x $b; }
  [ "$(curl -sfL https://dl.k8s.io/$V/bin/linux/amd64/$b.sha256)" = "$(sha256sum $b | cut -c1-64)" ] || { echo "checksum mismatch $b"; exit 1; }
done
if [ ! -x etcd ]; then
  curl -sfLO https://github.com/etcd-io/etcd/releases/download/$E/etcd-$E-linux-amd64.tar.gz
  curl -sfL https://github.com/etcd-io/etcd/releases/download/$E/SHA256SUMS | grep " etcd-$E-linux-amd64.tar.gz$" | sha256sum -c -
  tar xzf etcd-$E-linux-amd64.tar.gz --strip-components=1 etcd-$E-linux-amd64/etcd && rm etcd-$E-linux-amd64.tar.gz
fi
[ -x kwok ] || { curl -sfLo kwok https://github.com/kubernetes-sigs/kwok/releases/download/$KW/kwok-linux-amd64; chmod +x kwok; }
echo "kwok sha256 $(sha256sum kwok | cut -c1-64)"
cd "$W/run"; rm -rf etcd-data certs
openssl genrsa -out sa.key 2048 2>/dev/null; openssl rsa -in sa.key -pubout -out sa.pub 2>/dev/null
echo "captoken,admin,admin,system:masters" > tokens.csv
B=$W/bin
$B/etcd --data-dir etcd-data --listen-client-urls http://127.0.0.1:23790 --advertise-client-urls http://127.0.0.1:23790 --listen-peer-urls http://127.0.0.1:23800 > etcd.log 2>&1 &
sleep 3
$B/kube-apiserver --etcd-servers=http://127.0.0.1:23790 --secure-port=16443 --bind-address=127.0.0.1 --cert-dir=$PWD/certs \
  --service-account-key-file=$PWD/sa.pub --service-account-signing-key-file=$PWD/sa.key --service-account-issuer=https://kubernetes.default.svc \
  --token-auth-file=$PWD/tokens.csv --authorization-mode=RBAC --service-cluster-ip-range=10.96.0.0/16 > apiserver.log 2>&1 &
K="$B/kubectl --kubeconfig=$PWD/kc"
$K config set-cluster c --server=https://127.0.0.1:16443 --insecure-skip-tls-verify=true >/dev/null
$K config set-credentials a --token=captoken >/dev/null; $K config set-context x --cluster=c --user=a >/dev/null; $K config use-context x >/dev/null
for i in $(seq 60); do $K get --raw /readyz >/dev/null 2>&1 && break; sleep 1; done
$B/kube-controller-manager --kubeconfig=$PWD/kc --authentication-kubeconfig=$PWD/kc --authorization-kubeconfig=$PWD/kc \
  --service-account-private-key-file=$PWD/sa.key --root-ca-file=$PWD/certs/apiserver.crt --leader-elect=false --secure-port=0 --controllers='*,-csrsigning' > cm.log 2>&1 &
$B/kube-scheduler --kubeconfig=$PWD/kc --authentication-kubeconfig=$PWD/kc --authorization-kubeconfig=$PWD/kc --leader-elect=false --secure-port=0 > sched.log 2>&1 &
$B/kwok --kubeconfig=$PWD/kc --config=$HERE/kwok-stages.yaml --config=$HERE/kwok-volume-stages.yaml --manage-all-nodes=false \
  --manage-nodes-with-annotation-selector=kwok.x-k8s.io/node=fake --node-lease-duration-seconds=40 --cidr=10.0.0.1/24 --node-ip=10.0.0.1 > kwok.log 2>&1 &
sleep 5
$K apply -f $HERE/nodes.yaml >/dev/null; $K apply -f $HERE/storageclass.yaml >/dev/null
for i in $(seq 60); do [ "$($K get nodes --no-headers 2>/dev/null | grep -c ' Ready ')" = 6 ] && break; sleep 1; done
$K get nodes -L topology.kubernetes.io/zone
echo "export KUBECONFIG=$PWD/kc KUBECTL=$B/kubectl"
