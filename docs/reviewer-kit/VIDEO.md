# Two-minute video: shot list

Record the browser at 1920×1080 with large text. Say only what the screen shows.

| Time | On screen | Say |
| --- | --- | --- |
| 0:00 | The layout from the README | "This is TRIPWIRE. Twenty-four rules watch at once, and nothing polls." |
| 0:10 | The architecture figure | "Pin units keep the bit timing. Rules in two lanes react. Slower work runs from SRAM underneath." |
| 0:30 | [The demo link](https://tripwire-ide.netlify.app/?demo=together), pin trace | "One chip, two protocols. UART on one lane, I²C on the other." |
| 0:50 | Set the I²C period to 250, press Run | "I slow I²C down. UART does not notice." |
| 1:05 | `programs/usb_ls.trw`, the six slots | "The hardware was frozen. We then wrote this: a low-speed USB device in six rules. The host is simulated." |
| 1:25 | `docs/reports/RANDOM_DRAW.md`, results | "We let public randomness choose the next protocols. Here is what worked and what did not." |
| 1:45 | "Not done" row of the README | "There is no silicon yet, and no real device has been connected. Everything else is in the repository." |
