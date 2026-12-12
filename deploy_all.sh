#!/bin/bash
set -e
HOST="${1:-chip@100.125.26.52}"
scp -o ConnectTimeout=5 \
  /Users/blockbase/workspace/pocket-techkit/tech_learn.py \
  /Users/blockbase/workspace/pocket-techkit/tech_core.py \
  /Users/blockbase/workspace/pocket-postgres/pg_data.py \
  /Users/blockbase/workspace/pocket-postgres/pg_cases.py \
  /Users/blockbase/workspace/pocket-postgres/pg_labs.py \
  /Users/blockbase/workspace/pocket-postgres/pocket-postgres \
  /Users/blockbase/workspace/pocket-postgres/pocket-postgres.desktop \
  /Users/blockbase/workspace/pocket-mongo/mongo_data.py \
  /Users/blockbase/workspace/pocket-mongo/mongo_cases.py \
  /Users/blockbase/workspace/pocket-mongo/mongo_labs.py \
  /Users/blockbase/workspace/pocket-mongo/pocket-mongo \
  /Users/blockbase/workspace/pocket-mongo/pocket-mongo.desktop \
  /Users/blockbase/workspace/pocket-dotnet/dotnet_data.py \
  /Users/blockbase/workspace/pocket-dotnet/dotnet_cases.py \
  /Users/blockbase/workspace/pocket-dotnet/dotnet_labs.py \
  /Users/blockbase/workspace/pocket-dotnet/pocket-dotnet \
  /Users/blockbase/workspace/pocket-dotnet/pocket-dotnet.desktop \
  "$HOST:/tmp/"

ssh -o ConnectTimeout=5 "$HOST" 'echo chip | sudo -S bash -c "
  mkdir -p /usr/local/lib/pocket-techkit /usr/local/lib/pocket-postgres /usr/local/lib/pocket-mongo /usr/local/lib/pocket-dotnet
  install -m 644 /tmp/tech_learn.py /usr/local/lib/pocket-techkit/tech_learn.py
  install -m 644 /tmp/tech_core.py /usr/local/lib/pocket-techkit/tech_core.py
  install -m 644 /tmp/pg_data.py /usr/local/lib/pocket-postgres/pg_data.py
  install -m 644 /tmp/pg_cases.py /usr/local/lib/pocket-postgres/pg_cases.py
  install -m 644 /tmp/pg_labs.py /usr/local/lib/pocket-postgres/pg_labs.py
  install -m 755 /tmp/pocket-postgres /usr/local/bin/pocket-postgres
  install -m 644 /tmp/pocket-postgres.desktop /usr/share/applications/pocket-postgres.desktop
  install -m 644 /tmp/mongo_data.py /usr/local/lib/pocket-mongo/mongo_data.py
  install -m 644 /tmp/mongo_cases.py /usr/local/lib/pocket-mongo/mongo_cases.py
  install -m 644 /tmp/mongo_labs.py /usr/local/lib/pocket-mongo/mongo_labs.py
  install -m 755 /tmp/pocket-mongo /usr/local/bin/pocket-mongo
  install -m 644 /tmp/pocket-mongo.desktop /usr/share/applications/pocket-mongo.desktop
  install -m 644 /tmp/dotnet_data.py /usr/local/lib/pocket-dotnet/dotnet_data.py
  install -m 644 /tmp/dotnet_cases.py /usr/local/lib/pocket-dotnet/dotnet_cases.py
  install -m 644 /tmp/dotnet_labs.py /usr/local/lib/pocket-dotnet/dotnet_labs.py
  install -m 755 /tmp/pocket-dotnet /usr/local/bin/pocket-dotnet
  install -m 644 /tmp/pocket-dotnet.desktop /usr/share/applications/pocket-dotnet.desktop
  rm -f /tmp/tech_learn.py /tmp/tech_core.py /tmp/pg_data.py /tmp/pg_cases.py /tmp/pg_labs.py /tmp/mongo_data.py /tmp/mongo_cases.py /tmp/mongo_labs.py /tmp/dotnet_data.py /tmp/dotnet_cases.py /tmp/dotnet_labs.py /tmp/pocket-postgres* /tmp/pocket-mongo* /tmp/pocket-dotnet*
  python3 -m py_compile /usr/local/lib/pocket-techkit/tech_learn.py /usr/local/lib/pocket-techkit/tech_core.py /usr/local/lib/pocket-postgres/pg_data.py /usr/local/lib/pocket-mongo/mongo_data.py /usr/local/lib/pocket-dotnet/dotnet_data.py
"'
echo "DEPLOY_TECH_APPS_OK"
