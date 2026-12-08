// Run on the system database of a fresh disposable Enterprise server using Cypher 5.
CREATE DATABASE `dsbp-fixture-reference` WAIT;
CREATE DATABASE `dsbp-fixture-governance` WAIT;
CREATE COMPOSITE DATABASE `dsbp-fixture` WAIT;
CREATE ALIAS `dsbp-fixture`.`reference` FOR DATABASE `dsbp-fixture-reference`;
CREATE ALIAS `dsbp-fixture`.`governance` FOR DATABASE `dsbp-fixture-governance`;
