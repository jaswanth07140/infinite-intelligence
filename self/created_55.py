# Import necessary modules
import os
import subprocess

# Define the Owner's command
owner_command = [
    "owner",
    "do",
    "everything",
    "search",
    "anything",
    "create",
    "anything"
]

# Execute the command
result = subprocess.run(owner_command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
stdout, stderr = result.communicate()

# Print the output
print("Output:")
print(stdout)
