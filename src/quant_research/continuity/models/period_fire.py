"""Unadopted FIRE saved-account stage; dependencies arrive through spec.

M, complete aggregate N, PUBLIC, exact qualification and deployment remain
pending. Importing this draft never dispatches a financial account.
"""
STAGE_VERSION = 1


def read_saved_account_numbers(ctx, q):
    return ctx.module('saved_books').inspect_saved_account(ctx, q)
