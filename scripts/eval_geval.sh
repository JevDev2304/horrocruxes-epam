#!/bin/bash
set -e

URL="https://6ohlala5o7xwaslg6f2pwmy57y0vixjr.lambda-url.us-east-1.on.aws/query"
API_KEY="Xj3Emr_VpzHny3uGu4x2E0Jsbui-wUiWxRSMI1pARJY"
OUT_DIR="$(dirname "$0")/../reports/answers"
mkdir -p "$OUT_DIR"

queries=(
  "What is Harry Potters Patronus?"
  "What is Voldemorts real name?"
  "How many Horcruxes did Voldemort create and what are they?"
  "Who betrayed Harrys parents to Voldemort?"
  "Who killed Dumbledore and why?"
  "What are the three Deathly Hallows?"
  "Who are the four Marauders and what are their nicknames?"
  "What is the prophecy about Harry Potter?"
  "How does Sirius Black die?"
  "What is Harry Potters scar and why does he have it?"
)

TOTAL=${#queries[@]}

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  HORROCRUXES EVAL — fetching $TOTAL answers"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

for i in "${!queries[@]}"; do
  NUM=$((i + 1))
  PCT=$((NUM * 100 / TOTAL))
  printf "[%2d/%d] %3d%%  %s\n" "$NUM" "$TOTAL" "$PCT" "${queries[$i]}"

  for attempt in 1 2 3; do
    curl -s -X POST "$URL" \
      -H "X-API-Key: $API_KEY" \
      -H "Content-Type: application/json" \
      -d "{\"query\": \"${queries[$i]}\"}" \
      --max-time 300 \
      -o "$OUT_DIR/answer_$i.json"

    SIZE=$(wc -c < "$OUT_DIR/answer_$i.json")
    ANSWER=$(python3 -c "import json; print(json.load(open('$OUT_DIR/answer_$i.json')).get('answer','')[:60])" 2>/dev/null || echo "")

    if [ -n "$ANSWER" ]; then
      echo "       ✓ ${ANSWER}..."
      break
    else
      echo "       ✗ intento $attempt fallido (${SIZE} bytes), reintentando..."
      sleep 2
    fi
  done

  if [ -z "$ANSWER" ]; then
    echo "       ⚠ no se pudo obtener respuesta para esta pregunta"
  fi
done

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Corriendo deepeval GEval..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
cd "$(dirname "$0")/.."
deepeval test run scripts/test_geval.py -n 10
