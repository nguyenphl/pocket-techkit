#!/bin/bash
set -e
HOST="${1:-chip@100.125.26.52}"
scp -o ConnectTimeout=5 \
  /Users/blockbase/workspace/pocket-techkit/tech_learn.py \
  /Users/blockbase/workspace/pocket-techkit/tech_core.py \
  /Users/blockbase/workspace/pocket-techkit/tech_chaos.py \
  /Users/blockbase/workspace/pocket-postgres/pg_data.py \
  /Users/blockbase/workspace/pocket-postgres/pg_cases.py \
  /Users/blockbase/workspace/pocket-postgres/pg_labs.py \
  /Users/blockbase/workspace/pocket-postgres/pg_extra.py \
  /Users/blockbase/workspace/pocket-postgres/pocket-postgres \
  /Users/blockbase/workspace/pocket-postgres/pocket-postgres.desktop \
  /Users/blockbase/workspace/pocket-mongo/mongo_data.py \
  /Users/blockbase/workspace/pocket-mongo/mongo_cases.py \
  /Users/blockbase/workspace/pocket-mongo/mongo_labs.py \
  /Users/blockbase/workspace/pocket-mongo/mongo_extra.py \
  /Users/blockbase/workspace/pocket-mongo/pocket-mongo \
  /Users/blockbase/workspace/pocket-mongo/pocket-mongo.desktop \
  /Users/blockbase/workspace/pocket-dotnet/dotnet_data.py \
  /Users/blockbase/workspace/pocket-dotnet/dotnet_cases.py \
  /Users/blockbase/workspace/pocket-dotnet/dotnet_labs.py \
  /Users/blockbase/workspace/pocket-dotnet/dotnet_extra.py \
  /Users/blockbase/workspace/pocket-dotnet/pocket-dotnet \
  /Users/blockbase/workspace/pocket-dotnet/pocket-dotnet.desktop \
  /Users/blockbase/workspace/pocket-msa/msa_data.py \
  /Users/blockbase/workspace/pocket-msa/msa_core_a.py \
  /Users/blockbase/workspace/pocket-msa/msa_core_b.py \
  /Users/blockbase/workspace/pocket-msa/msa_cases.py \
  /Users/blockbase/workspace/pocket-msa/msa_labs.py \
  /Users/blockbase/workspace/pocket-msa/msa_chaos.py \
  /Users/blockbase/workspace/pocket-msa/pocket-msa \
  /Users/blockbase/workspace/pocket-msa/pocket-msa.desktop \
  "$HOST:/tmp/"

ssh -o ConnectTimeout=5 "$HOST" 'echo chip | sudo -S bash -e -c "
  mkdir -p /usr/local/lib/pocket-techkit /usr/local/lib/pocket-postgres /usr/local/lib/pocket-mongo /usr/local/lib/pocket-dotnet /usr/local/lib/pocket-msa
  install -m 644 /tmp/tech_learn.py /usr/local/lib/pocket-techkit/tech_learn.py
  install -m 644 /tmp/tech_core.py /usr/local/lib/pocket-techkit/tech_core.py
  install -m 644 /tmp/tech_chaos.py /usr/local/lib/pocket-techkit/tech_chaos.py
  install -m 644 /tmp/pg_data.py /usr/local/lib/pocket-postgres/pg_data.py
  install -m 644 /tmp/pg_cases.py /usr/local/lib/pocket-postgres/pg_cases.py
  install -m 644 /tmp/pg_labs.py /usr/local/lib/pocket-postgres/pg_labs.py
  install -m 644 /tmp/pg_extra.py /usr/local/lib/pocket-postgres/pg_extra.py
  install -m 755 /tmp/pocket-postgres /usr/local/bin/pocket-postgres
  install -m 644 /tmp/pocket-postgres.desktop /usr/share/applications/pocket-postgres.desktop
  install -m 644 /tmp/mongo_data.py /usr/local/lib/pocket-mongo/mongo_data.py
  install -m 644 /tmp/mongo_cases.py /usr/local/lib/pocket-mongo/mongo_cases.py
  install -m 644 /tmp/mongo_labs.py /usr/local/lib/pocket-mongo/mongo_labs.py
  install -m 644 /tmp/mongo_extra.py /usr/local/lib/pocket-mongo/mongo_extra.py
  install -m 755 /tmp/pocket-mongo /usr/local/bin/pocket-mongo
  install -m 644 /tmp/pocket-mongo.desktop /usr/share/applications/pocket-mongo.desktop
  install -m 644 /tmp/msa_data.py /usr/local/lib/pocket-msa/msa_data.py
  install -m 644 /tmp/msa_core_a.py /usr/local/lib/pocket-msa/msa_core_a.py
  install -m 644 /tmp/msa_core_b.py /usr/local/lib/pocket-msa/msa_core_b.py
  install -m 644 /tmp/msa_cases.py /usr/local/lib/pocket-msa/msa_cases.py
  install -m 644 /tmp/msa_labs.py /usr/local/lib/pocket-msa/msa_labs.py
  install -m 644 /tmp/msa_chaos.py /usr/local/lib/pocket-msa/msa_chaos.py
  install -m 755 /tmp/pocket-msa /usr/local/bin/pocket-msa
  install -m 644 /tmp/pocket-msa.desktop /usr/share/applications/pocket-msa.desktop
  install -m 644 /tmp/dotnet_data.py /usr/local/lib/pocket-dotnet/dotnet_data.py
  install -m 644 /tmp/dotnet_cases.py /usr/local/lib/pocket-dotnet/dotnet_cases.py
  install -m 644 /tmp/dotnet_labs.py /usr/local/lib/pocket-dotnet/dotnet_labs.py
  install -m 644 /tmp/dotnet_extra.py /usr/local/lib/pocket-dotnet/dotnet_extra.py
  install -m 755 /tmp/pocket-dotnet /usr/local/bin/pocket-dotnet
  install -m 644 /tmp/pocket-dotnet.desktop /usr/share/applications/pocket-dotnet.desktop
  rm -f /tmp/tech_learn.py /tmp/tech_core.py /tmp/tech_chaos.py /tmp/pg_data.py /tmp/pg_cases.py /tmp/pg_labs.py /tmp/mongo_data.py /tmp/mongo_cases.py /tmp/mongo_labs.py /tmp/dotnet_data.py /tmp/dotnet_cases.py /tmp/dotnet_labs.py /tmp/msa_*.py /tmp/pocket-msa* /tmp/pocket-postgres* /tmp/pocket-mongo* /tmp/pocket-dotnet*
  rm -f /tmp/pg_extra.py /tmp/mongo_extra.py /tmp/dotnet_extra.py
  python3 -m py_compile /usr/local/lib/pocket-techkit/tech_learn.py /usr/local/lib/pocket-techkit/tech_core.py /usr/local/lib/pocket-techkit/tech_chaos.py /usr/local/lib/pocket-postgres/pg_data.py /usr/local/lib/pocket-mongo/mongo_data.py /usr/local/lib/pocket-dotnet/dotnet_data.py /usr/local/lib/pocket-msa/msa_data.py
"'
# Kiểm tra thật sự trên CHIP: nạp cả 4 SPEC (bắt ImportError, file thiếu) — chỉ đọc
ssh -o ConnectTimeout=5 "$HOST" python3 - <<'PY'
import sys
for p in ("techkit", "postgres", "mongo", "dotnet", "msa"):
	sys.path.insert(0, "/usr/local/lib/pocket-" + p)
sys.dont_write_bytecode = True
import pg_data, mongo_data, dotnet_data, msa_data, tech_core
for m in (pg_data, mongo_data, dotnet_data, msa_data):
	reg = tech_core.build_registry(m.SPEC)
	print("OK", m.SPEC["app_id"], len(reg), "items")
PY
echo "DEPLOY_TECH_APPS_OK"
