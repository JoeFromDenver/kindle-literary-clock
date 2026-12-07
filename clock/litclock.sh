#!/bin/sh
# Name: Lit Clock
# Author: Arrakis
#
# Tapped in the Kindle library (or from KUAL), this hands the screen back to
# the clock.
#
# The framework runs this script, so the work happens in a detached session:
# `stop framework` kills the framework's process tree, which includes this
# script and anything it forked normally. setsid puts the worker in its own
# session so it survives long enough to stop X and start the clock.

setsid sh /mnt/us/timelit/litclock-run.sh >/mnt/us/litclock.log 2>&1 &
