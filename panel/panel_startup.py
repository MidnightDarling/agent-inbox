"""Starting the panel when the user signs in: whether the system does it, and switching that on and off.

It is off until the user switches it on. Only the system knows how it stands: the user can switch the entry off or delete it there, and
once the program has been moved, the entry leads to where it was. So nothing of it is kept with the panel's settings. The system is
asked anew at every look, and nothing here changes the entry but `switch`, which follows a press on the page.

PRIVACY.md tells the users which entry that is. What is said there and what is done here have to stay the same.
"""
import logging

from sign_in import NotInstalled, SwitchedOff, TooLong
import system

# Why the system did not do it, by the name the page has words for. Whatever else goes wrong has one name of its own.
WHY = {TooLong: "tooLong", NotInstalled: "notInstalled", SwitchedOff: "switchedOff", PermissionError: "denied"}
OTHERWISE = "failed"


class Startup:
    """What the system says of starting this program at sign-in. It is asked and told by one thread at a time (`Kept`)."""

    def __init__(self):
        # The kind of error it could last not be told for, so that it is written down once.
        self._trouble = None
        # Whether the system was told not to open the panel at sign-in by itself as well.
        self._once = False

    def now(self):
        """Whether the system starts this program at the next sign-in, or None where a system has no such thing."""
        ours = system.startup_command()
        if not ours:
            return None
        on, trouble = False, None
        try:
            # Neither system tells capitals in a path apart, as a rule.
            on = system.current_startup().casefold() == ours.casefold()
            if on != self._once and system.open_again(not on):
                self._once = on
        except Exception as error:  # Whatever it is, the replies must not wait for it. An entry nobody can read starts nothing.
            trouble = type(error).__name__
        if trouble and trouble != self._trouble:
            logging.warning("Whether the panel starts at sign-in could not be told: %s", trouble)
        self._trouble = trouble
        return on

    def switch(self, on):
        """Have the system start this program at sign-in from now on, or no longer. Answers why it does not, by a name of WHY, or None where it does."""
        trouble, why = "the system does not go by it", OTHERWISE
        try:
            system.set_startup(on)
        except OSError as error:
            trouble, why = type(error).__name__, next((name for kind, name in WHY.items() if isinstance(error, kind)), OTHERWISE)
        if self.now() is on:
            return None
        logging.warning("Starting at sign-in could not be switched %s: %s", "on" if on else "off", trouble)
        return why
