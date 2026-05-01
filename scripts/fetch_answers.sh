#!/bin/bash
URL="https://6ohlala5o7xwaslg6f2pwmy57y0vixjr.lambda-url.us-east-1.on.aws/query"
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

echo "Launching ${#queries[@]} Lambda calls in parallel..."
for i in "${!queries[@]}"; do
  (
    curl -s -X POST "$URL" \
      -H "Content-Type: application/json" \
      -d "{\"query\": \"${queries[$i]}\"}" \
      --max-time 300 \
      -o "$OUT_DIR/answer_$i.json"
    echo "✓ [$((i+1))/${#queries[@]}] ${queries[$i]:0:55}"
  ) &
done

wait
echo ""
echo "All answers saved to $OUT_DIR"
