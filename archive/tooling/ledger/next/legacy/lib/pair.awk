# pair.awk - a chargeback reversed in the same run nets to nothing; drop both legs
BEGIN { FS = "|" }

NR == FNR {
    if ($3 == "CHBK") cb[$1, $2] = 1
    if ($3 == "CHBR") rv[$1, $2] = 1
    next
}

$3 == "CHBK" && (($1, $2) in rv) { next }
$3 == "CHBR" && (($1, $2) in cb) { next }
{ print }
