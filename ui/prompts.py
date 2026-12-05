"""Prompter: validated console input. Input/output functions are injectable for tests."""
from utils.errors import ValidationError


class Prompter:
    def __init__(self, input_fn=input, output_fn=print):
        self._in, self._out = input_fn, output_fn

    def say(self, text=""):
        self._out(text)

    def ask(self, prompt):
        return self._in(prompt)

    def ask_valid(self, prompt, validator, *args, default=None, **kwargs):
        """Repeat until ``validator`` accepts the answer (Enter returns ``default`` when given)."""
        while True:
            raw = self.ask(prompt)
            if default is not None and not raw.strip():
                return default
            try:
                return validator(raw, *args, **kwargs)
            except ValidationError as exc:
                self.say(f"  ! {exc}")

    def confirm(self, prompt):
        while True:
            answer = self.ask(f"{prompt} (y/n): ").strip().lower()
            if answer in ("y", "yes"):
                return True
            if answer in ("n", "no"):
                return False
            self.say("  ! Please answer y or n.")

    def menu(self, title, options):
        """Show a numbered menu; returns the chosen option's number as text."""
        from utils.validators import validate_menu_choice
        self.say(f"\n=== {title} ===")
        for number, label in options:
            self.say(f"  {number}. {label}")
        valid = [number for number, _ in options]
        return self.ask_valid("Choose an option: ", validate_menu_choice, valid)

    def pause(self):
        self.ask("\nPress Enter to continue...")
