#!/bin/bash
# Stop the processes started by up.sh WORKDIR (matched by that workdir's binaries only).
W=${1:?workdir}; P="^$W/bin/(kwok|kube-scheduler|kube-controller-manager|kube-apiserver|etcd) "
pkill -f "$P"; for i in $(seq 30); do pgrep -f "$P" >/dev/null || break; sleep 1; done; echo stopped
