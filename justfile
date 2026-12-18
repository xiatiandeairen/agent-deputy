# Unit tests for the ad command.
test:
    python3 -m unittest discover -s cli/tests -v

# Put ad on PATH; run from the main checkout so the link outlives task worktrees.
install:
    mkdir -p ~/.local/bin
    ln -sf "{{justfile_directory()}}/cli/ad" ~/.local/bin/ad
