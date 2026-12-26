"""Convert existing verified release archives into upload-safe data packs."""
import argparse
from pathlib import Path
from studio.runtime_pack import wrap_archive

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    path = wrap_archive(args.archive, args.output)
    print('Upload the .pack and .sha256 files from:', path.parent)
