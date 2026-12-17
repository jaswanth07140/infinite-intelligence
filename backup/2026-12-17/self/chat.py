"""
Generation 28 – chat.py
A minimal interactive chat that uses the tiny bigram model (model.py)
and keeps a short‑term memory of the last user line.
"""

import json
from pathlib import Path
from model import generate
from memory import remember, recall

def main() -> None:
    """Run the chat loop."""
    print("Welcome to Infinite Code chat! Type 'quit' to exit.")
    while True:
        try:
            user = input("> ")
        except EOFError:        # Ctrl‑D / EOF
            print()
            break
        if user.lower() == "quit":
            break
        # Remember the last user line
        remember("last_user", user)
        # Let the tiny bigram model reply (just a demo – no real NLP)
        response = generate(seed=user, n=40)
        print(response)

    print("Goodbye!")

if __name__ == "__main__":
    main()
