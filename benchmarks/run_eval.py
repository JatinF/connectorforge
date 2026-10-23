"""Write the measured baseline. This does not call a hosted model."""

from connectorforge.evaluations import run_and_write


def main() -> None:
    path = run_and_write()
    print(path)


if __name__ == "__main__":
    main()
