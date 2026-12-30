# Essai de GLUEMAP sur Downtown

But : voir si [GLUEMAP](https://github.com/colmap/gluemap) relie mieux les trois vidéos de
Downtown que COLMAP.

## Résultat (112 images, 45 min)

112/112 images alignées, 75 898 points, erreur 0,76 px. PSNR 26,48, SSIM 0,831 (non comparables
directement à `batiment_2`).

| Part des points vue par une autre vidéo | `dubai_02` | `dubai_05` | `dubai_11` |
|---|---|---|---|
| COLMAP (`batiment_2`) | 0,2 % | 2,9 % | 3,2 % |
| GLUEMAP | 0,2 % | 3,0 % | 2,4 % |

**GLUEMAP ne relie pas mieux les vidéos.** Les rendus n'ont pas été comparés à l'œil.

## Ce qui avait été vérifié avant (commit `bb5e0b3`, Ubuntu 24.04, sans carte graphique)

- L'extension C++ se compile avec les paquets Ubuntu, avec PyTorch 2.7.1.
- `gluemap-demo --help` démarre et les classes des modèles s'importent.
- Il manque la dépendance `click` pour la commande `hf`.
- GLUEMAP fige PyTorch 2.4.1. La RTX 5070 Ti (sm_120) demande un PyTorch construit avec
  CUDA 12.8 : on installe donc la version 2.7.1+cu128, hors des consignes officielles.

## Pièges rencontrés

- Lancer les commandes depuis `~/gluemap` (chemins relatifs des poids et de la configuration).
- Avec PyTorch 2.7.1, les poids se chargent seulement après
  `export TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1`. Ce réglage autorise un fichier de poids à exécuter du
  code : ne l'utiliser qu'avec les fichiers officiels ci-dessous.

## Licence

Les poids Pi3, utilisés par défaut, sont en
[CC BY-NC 4.0](https://github.com/yyfz/Pi3) (usage non commercial). Les licences des autres poids
n'ont pas été vérifiées.

## Étapes

PowerShell **en administrateur** (une fois, puis redémarrer si demandé) :

    wsl --install -d Ubuntu-24.04

Dans Ubuntu (`wsl -d Ubuntu-24.04`) :

    nvidia-smi
    sudo apt update && sudo apt install -y git cmake build-essential libeigen3-dev libceres-dev libmetis-dev libboost-dev pybind11-dev python3-venv wget
    git clone https://github.com/colmap/gluemap.git ~/gluemap && cd ~/gluemap
    git checkout bb5e0b3 && git submodule update --init --recursive
    python3 -m venv ~/gmv && source ~/gmv/bin/activate
    pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
    python -c "import tomllib; print('\n'.join(d for d in tomllib.load(open('pyproject.toml','rb'))['project']['dependencies'] if not d.startswith('torch')))" > req.txt
    printf 'torch==2.7.1\ntorchvision==0.22.1\n' > pins.txt
    pip install -r req.txt -c pins.txt click
    pip install --no-deps -e .
    python -c "import torch; print(torch.__version__); print(torch.ones(1).cuda() + 1)"

La dernière commande doit afficher `2.7.1+cu128` puis un tenseur, sans avertissement `sm_120`.
`pip check` signalera l'écart de version de PyTorch : c'est attendu.

Poids des modèles :

    mkdir -p checkpoints
    wget -O checkpoints/dino_salad.ckpt https://github.com/serizba/salad/releases/download/v1.0.0/dino_salad.ckpt
    hf download facebook/VGGSfM vggsfm_v2_tracker.pt --local-dir checkpoints
    mv checkpoints/vggsfm_v2_tracker.pt checkpoints/vggsfm_v2_0_0_track_predictor.bin
    hf download yyfz233/Pi3 model.safetensors --local-dir checkpoints
    mv checkpoints/model.safetensors checkpoints/pi3.safetensors
    hf download doppelgangers25/doppelgangers_plusplus checkpoint-dg+visym.pth --local-dir checkpoints

Calcul, sur une copie des images (les lots sont réduits par prudence pour 12 Go) :

    cd ~/gluemap && export TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1
    mkdir -p ~/essai/images
    cp /mnt/d/UrbanKintsugi/data/poses_multi/batiment_2/images/*.jpg ~/essai/images/
    gluemap-demo --config configs/example.yaml --images_path ~/essai/images --intrinsics_mode PER_CAMERA --batch_size 4 --retrieval_batch_size 8 --write_path ~/essai/resultat 2>&1 | tee ~/essai/journal.txt
    mkdir -p /mnt/d/UrbanKintsugi/data/gluemap
    cp -r ~/essai/resultat/gluemap_aba ~/essai/images ~/essai/journal.txt /mnt/d/UrbanKintsugi/data/gluemap/

Retour dans PowerShell, dans l'environnement `urbankintsugi` :

    python -m urbankintsugi.import_model data\gluemap\gluemap_aba --images data\gluemap\images --out data\poses_multi\downtown_gluemap
    python -m urbankintsugi.diagnostic data\poses_multi\batiment_2
    python -m urbankintsugi.diagnostic data\poses_multi\downtown_gluemap
    python -m urbankintsugi.train data\poses_multi\downtown_gluemap

## Comment juger

Comparer la part de points vus par une autre vidéo (diagnostic), puis **regarder les deux rendus**.
L'erreur en pixels et le nombre d'images alignées ont déjà trompé sur ce projet.
