# YGO HD card downloader

## Description

This simple Python script download all HD card images from [YGOPRODeck](https://ygoprodeck.com/card-database/) card database for apps like EdoPro

## Features

* Download all YGO card images and save them to a folder on your computer

## Requirements

* Windows machine with the latest version of Python 3 installed
* At least 3 GB of free disk space
* A decent internet connection

## Installation

1. **Open Windows Terminal, CMD or any terminal of your choice**

2. **Clone the repository:**

```bash
git clone https://github.com/dungprolhvn/EdoPro-HD-cards-downloader.git
cd EdoPro-HD-cards-downloader
```

3. **Install dependencies:**

After cloning the repository, run the following command

```bash
pip install -r requirements.txt
```

* This command will install all necessary modules needed by the script

## Usage

Inside the same terminal, run

```bash
python ygo_downloader.py -f [Target folder] -a [Download attempts] -r [Number of retries] -w [Workers] [-n]
```

* `-f`, `--target-folder`: The **absolute path** of the folder to save downloaded images (default: `C:\ProjectIgnis\pics`)
* `-a`, `--download-attempts`: Maximum number of download attempts for a single card image in case of failure (default: `3`)
* `-r`, `--retry`: Maximum number of retry rounds for card images that failed after all attempts (default: `3`)
* `-n`, `--new-only`: Only download new card images that are not already present in the target folder
* `-w`, `--workers`: Number of concurrent download worker threads, from `1` to `10` (default: `6`, calculated from YGOPRODeck's rate limit)
* Any arguments can be omitted and the program will use their default values
* If defaults are fine, simply run `python ygo_downloader.py` to download all card images, or `python ygo_downloader.py --new-only` to download only missing/new cards

## Credit

* All card images are downloaded at no cost from [YGOPRODeck](https://ygoprodeck.com/card-database/), you can buy the [Premium subscription](https://ygoprodeck.com/premium/) to support them
