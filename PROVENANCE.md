<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# Provenance

This file records how far the instruction encodings in this module have been
validated, and what anyone adding or correcting an encoding must document.
For a reverse-engineering project that matters more than it does in most
codebases, both for licence hygiene and so that anyone correcting an encoding
knows what the original claim rested on.

## Licence

This module is AGPL-3.0-or-later; see LICENSE.

## Validation status

This module is **not** fully validated against a reference disassembler.
`tests/test_ir3_xml_validation.py` checks each constructor's opcode bits
against Mesa's ir3 isaspec XML (run it with `MESA_DIR` set; see
DEVELOPMENT.md). Decoded output has not been compared with `ir3_disasm` on
real shader binaries, so operand decoding should be treated as best-effort.

## Contributing

Anyone adding or correcting an encoding must say how they established it —
see CONTRIBUTING.md. Contributions derived from differently-licensed projects
may require an attribution notice, and in some cases cannot be accepted.
