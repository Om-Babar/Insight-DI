"""Optional independent synthetic replication. Writes outside the platform dataset."""
from generate_forecast import main, ROOT
from prepare_forecast import build_splits

if __name__ == '__main__':
    path = ROOT / '.replication_821'
    main(seed=821, output=path)
    build_splits(path)
