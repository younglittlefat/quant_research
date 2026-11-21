Option Explicit

If WScript.Arguments.Count <> 1 Then WScript.Quit 2
If Not IsNumeric(WScript.Arguments(0)) Then WScript.Quit 2

Dim remaining
Dim interval
remaining = CDbl(WScript.Arguments(0))
If remaining < 0 Then WScript.Quit 2

Do While remaining > 0
    interval = remaining
    If interval > 60 Then interval = 60
    WScript.Sleep CLng(interval * 1000)
    remaining = remaining - interval
Loop

WScript.Quit 0
