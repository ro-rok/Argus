# Applying the patches

The work is on the local branch `dev/reliability-design-upgrade`, not pushed.
These patches are a portable copy. `MANIFEST.json` records `base_sha` and
`final_tree`.

```bash
git switch -c reliability-upgrade <base_sha>
```

```bash
git apply --index --binary --whitespace=nowarn patches/full.patch
```

```bash
git write-tree
```

The last command should print `final_tree`.

`patches/reliability.patch` (everything outside `frontend/`: backend,
evaluation, experiment records and documents) and `patches/frontend.patch`
(everything under `frontend/`) are the two halves of the full patch. Each applies to the base on its own; the frontend's publish tests
need both, because published files are checked against the records.
