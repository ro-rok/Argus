# Applying the patches

The branch `dev/chaos-lab-debugger` is already pushed to the repository, so the
normal route is to merge it. These patches are a portable copy.

Base commit: see `MANIFEST.json` (`base_sha`), the tip of `main` when work began.

## Everything at once

```bash
git switch -c chaos-lab <base_sha>
```

```bash
git apply --index --whitespace=nowarn patches/full.patch
```

## One commit at a time

```bash
for p in patches/steps/*.patch; do git apply --index --whitespace=nowarn "$p" && git commit -qm "$(basename "$p" .patch)"; done
```

Each patch applies on top of the previous one, in file-name order.

## Check

`MANIFEST.json` records `final_tree`, the tree hash of the finished branch. After
applying, this should print the same value:

```bash
git write-tree
```

Then run the tests in `TEST_REPORT.md`.

The patches carry no commit metadata, so authorship is yours when you commit.
