import configparser
import subprocess
from libs.Config import config

# Path to the configuration file
CONFIG_FILE = "conf/android.instance.list.ini"

# Load the configuration
instance_config = configparser.ConfigParser()
instance_config.read(CONFIG_FILE)
sections = instance_config.sections()

# Iterate over each section (instance) in the config
for index, section in enumerate(sections):
    vm_name = instance_config.get(section, "vm_name")

    # Command to backup the instance
    cmd = (
        f'{config.ldplayer_path} backup --name {vm_name} '
        f'--file "{config.ldplayer_backup_path}{vm_name}.ldbk"'
    )

    # Uncomment to restore instead of backup
    # cmd = (
    #     f'{config.ldplayer_path} restore --index {index} '
    #     f'--file "{config.ldplayer_backup_path}{vm_name}.ldbk"'
    # )

    print(cmd)

    # Run the command silently (suppress stdout and stderr)
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)