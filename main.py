"""Launch Piyasa from source or a packaged executable."""

from piyasa.windows import single_instance


def main():
    with single_instance() as primary:
        if not primary:
            return

        # Only the first launch needs the UI and market data libraries.
        from piyasa.widget import main as run_widget

        run_widget()


if __name__ == "__main__":
    main()
