# SMS-NAT : Identité Visuelle et Thème

Ce document décrit le thème visuel unifié pour l'application SMS-NAT (Interface Web Gateway et Application Android).

## Concept Global : "Cyber-Security / Neon Noir"
L'application adopte une esthétique **Cyberpunk moderne** inspirée des consoles de sécurité et des interfaces futuristes. Le design privilégie le contraste élevé, la lisibilité sur fond sombre et des effets de lumière neon.

## Palette de Couleurs

### Couleurs Principales
| Usage | Valeur Hex | CSS Variable | Android Color |
| :--- | :--- | :--- | :--- |
| **Fond (Background)** | `#050505` | `--bg-color` | `bg_dark` |
| **Cartes (Surfaces)** | `#141414` | `--card-bg` | `card_bg` |
| **Primaire (Neon Cyan)** | `#00f3ff` | `--neon-cyan` | `neon_cyan` |
| **Secondaire (Neon Magenta)** | `#ff00ff` | `--neon-magenta` | `neon_magenta` |

### Couleurs de Texte
- **Texte Principal :** `#ffffff` (Blanc pur pour un contraste maximal)
- **Texte Secondaire :** `#a0a0a0` (Gris pour les métadonnées et descriptions)

---

## Typographie

### Polices de Caractères (Web)
1. **Orbitron** : Utilisée pour les titres (`<h1>`, `<h2>`) et les labels importants. Apporte le côté futuriste/technologique.
2. **Inter** : Utilisée pour le corps de texte. Offre une excellente lisibilité.
3. **Monospace / JetBrains Mono** : Utilisée pour les logs, les adresses IP et les identifiants techniques.

### Styles
- **Titres :** `letter-spacing: 4px` pour un look "high-tech".
- **Labels :** `text-transform: uppercase`, `font-weight: 700`.

---

## Composants Visuels Clés

### 1. Effet Néon (Glow)
Les boutons et les éléments actifs utilisent un `text-shadow` et `box-shadow` diffusant la couleur cyan ou magenta.
```css
.neon-text {
    color: var(--neon-cyan);
    text-shadow: 0 0 10px rgba(0, 243, 255, 0.5);
}
```

### 2. Glassmorphism
Les cartes (`stat-card`, `glass`) utilisent une semi-transparence avec un flou d'arrière-plan.
```css
.glass {
    background: rgba(20, 20, 20, 0.7);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(255, 255, 255, 0.1);
}
```

### 3. États Interactifs
- **Hover :** Inversion des couleurs avec expansion de l'ombre néon.
- **Focus :** Bordure lumineuse cyan pour les champs de saisie.

---

## Cohérence Multi-Plateforme
Le thème est partagé entre le Gateway (CSS) et l'App Android (XML resources) pour assurer une expérience utilisateur fluide et reconnaissable.
