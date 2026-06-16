import subprocess


def notify(summary: str, body: str = '', urgency: str = 'normal') -> None:
    cmd = ['notify-send', '--urgency', urgency, summary]
    if body:
        cmd.append(body)
    subprocess.run(cmd, check=False)
