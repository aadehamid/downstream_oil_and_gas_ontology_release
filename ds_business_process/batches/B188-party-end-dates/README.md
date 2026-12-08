# Party end dates

DSBP-DEC-0320 adds an optional end-date constraint to the eight Party shapes already checking the start date that lacked an end-date limit. A record can have one effective end date or an open interval. Party Role has the equivalent existing guard. Party Transaction Association and any other carrier outside those nine dated shapes require a separate decision. [Review and scope](../../research/party-end-date-validation.md)

The batch replays the current Party candidate from the historical builder and compares the working files byte for byte. The test finds all nine dated shapes and checks their original and amended behavior. It includes one date, no date and two dates. The RDF declarations and examples come from the prior batch. [Replay](../../validation/replay_structural_annotations.py)
