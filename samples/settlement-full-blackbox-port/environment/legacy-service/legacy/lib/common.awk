# shared helpers

function trim(s) {
    gsub(/^[ \t]+/, "", s)
    gsub(/[ \t]+$/, "", s)
    return s
}

function fmt2(x) {
    return sprintf("%.2f", x)
}

function isnum(s) {
    return s ~ /^[-+]?[0-9]*\.?[0-9]+/
}
