# Filesystem adapter contract

Expose bounded operations such as list, read, search, diff, create and patch. Resolve paths against an explicit workspace root; reject traversal outside scope unless separately authorized. Preserve encoding and line endings. Return exact paths and byte/line ranges. Require confirmation for broad delete/overwrite operations.
