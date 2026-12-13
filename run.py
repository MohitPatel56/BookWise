"""Entry point for running BookWise locally or via Flask CLI."""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
