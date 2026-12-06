# Mega YAML Maker for Archipelago

The goal of this tool is to concatenate multiple Archipelago YAML files together to make a "Mega YAML" that will randomly pick one of the games in the pool for you to play.  This way you can keep each individual YAML separate and only drop in what you want, when you want it.  Also supports multiple pools if you want to play multiple games with potentially different lists.  Code is AI assisted, however it is still ultimately designed, managed, tested, confirmed and signed off by myself. 

Requires: Python 3.9

```sh
python3 -m pip install -r requirements.txt
python3 app.py
```

By default, there is one pool, and arbitrary number of pools can be added.  You should rename each pool as that is the name you will use for connecting.  Pascal case is loosely enforced on the pool names.  In short, when saving it removes spaces and capitalizes words.  After choosing a directory, you can select a YAML and add it to a pool with its corresponding plus icon.  The X deletes the currently selected game from that pool.  The trash icon removes that pool.

<img width="756" height="590" alt="image" src="https://github.com/user-attachments/assets/ecb056df-c261-4b08-bb45-e81cc698fb39" />

