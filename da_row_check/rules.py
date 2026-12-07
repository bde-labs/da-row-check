MAX_BYTES = 1000000
USAGE = "error: expected one argument: CSV_FILE or -"
COLUMNS = ("tax_year", "box1a", "box1b", "box1c", "box1d", "box1e", "box1f", "box1g", "box2", "box6", "box9", "box11a")
PLACEHOLDER = "999999999"
NFT_NAME = "Specified NFTs"
VARIOUS = "VARIOUS"
DIGITS = "0123456789"
ALNUM = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz" + DIGITS
OPTIONAL_METHODS = ("stablecoin", "nft")
TERMS = ("ST", "LT")
INFO_IDS = ("zero-basis-info",)
CHECK_IDS = (
    "asset-id", "units-and-dates", "proceeds-basis", "checkbox-logic",
    "basis-missing", "basis-flag-without-basis", "box2-missing", "optional-method-flags", "term-missing",
    "zero-basis-info",
)
ZERO_BASIS_TEXT = "box1g is zero; -0- belongs in box 1g only when the asset really had zero basis"
