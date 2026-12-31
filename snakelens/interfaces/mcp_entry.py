import sys
from snakelens.interfaces.cli import main


def serve():
    sys.argv[1:1] = ["mcp", "serve"]
    main()


if __name__ == "__main__":
    serve()
