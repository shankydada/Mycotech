# MycoTech

AI climate control for mushroom rooms, and later for other crops grown indoors.

- [`website/`](website): live 3D grow room run by the trained network, a simulation lab, the test results and a 65 second film with sound. Download the folder, then open a page in Chrome or Edge. Nothing to install.
  - `dashboard.html`: what a grower sees. Three simulated rooms run live by the AI, with alarms and advice in English and Hindi.
  - `lab.html`: the AI at work. Virtual sensors, a 3D room, fixed rules and learned estimates side by side.
  - `index.html`: the full website.
- [`mycobrain/`](mycobrain): the AI, the digital twin it trained in, the live learner, the safety rules and the tests.
- [`presentation/`](presentation): the pitch deck.
- `MycoTech-GrowOS-Pilot.zip`: sensor, relay and dashboard software for a Raspberry Pi.

The AI has been trained and tested in simulation only. A supervised pilot in a real room is the next step.
