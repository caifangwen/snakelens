import sys
from cli import main


def serve():
    sys.argv[1:1] = ["mcp", "serve"]
    main()


if __name__ == "__main__":
    serve()
