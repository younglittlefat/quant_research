"""Run the local read-only observatory: python -m quant_research_observatory."""
import argparse

import uvicorn

from .app import DashboardService, create_app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8788)
    parser.add_argument('--workspace')
    parser.add_argument('--refresh-seconds', type=int, default=600,
                        help='Automatic lightweight revision check interval; 0 means manual refresh only')
    args = parser.parse_args()
    uvicorn.run(create_app(DashboardService(workspace=args.workspace, refresh_seconds=args.refresh_seconds)),
                host='127.0.0.1', port=args.port)


if __name__ == '__main__':
    main()
