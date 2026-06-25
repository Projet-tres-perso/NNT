def test_logic():
    # Logic copied from nat_engine.py for isolated verification
    ZW_ZERO = "\u200b"
    ZW_ONE = "\u200c"
    ZW_MARKER = "\u200d"
    
    def encode(nat_id):
        binary = "".join(format(ord(c), "08b") for c in nat_id)
        encoded = binary.replace("0", ZW_ZERO).replace("1", ZW_ONE)
        return f"{ZW_MARKER}{encoded}{ZW_MARKER}"

    def decode(encoded_tag):
        # Extract content between markers
        import re
        stealth_pattern = re.compile(f"{ZW_MARKER}([{ZW_ZERO}{ZW_ONE}]+){ZW_MARKER}")
        match = stealth_pattern.search(encoded_tag)
        if not match: return None
        
        encoded = match.group(1)
        binary = encoded.replace(ZW_ZERO, "0").replace(ZW_ONE, "1")
        
        nat_id = ""
        for i in range(0, len(binary), 8):
            byte = binary[i:i+8]
            nat_id += chr(int(byte, 2))
        return nat_id

    # Test cases
    nat_ids = ["ABCD1234", "XY99ZZ", "12345678"]
    for nid in nat_ids:
        tag = encode(nid)
        decoded = decode(tag)
        print(f"Testing ID: {nid}")
        print(f"Encoded length: {len(tag)}")
        print(f"Decoded ID: {decoded}")
        assert decoded == nid
        print("✓ Success\n")

if __name__ == "__main__":
    test_logic()
