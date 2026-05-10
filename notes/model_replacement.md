# Model Replacement Workflow

Warcraft III units store model references as data paths. A DotA hero can keep its original gameplay data while using a different model.

Basic workflow:

```text
1. Extract or prepare a custom .mdx model.
2. Collect all .blp textures referenced by the model.
3. Import the .mdx and .blp files into a copy of the .w3x map.
4. Preserve texture paths expected by the model, or edit the model to reference new paths.
5. Change the hero unit's model field to the imported .mdx path.
6. Test the map in Warcraft III.
```

Important implementation details:

```text
The .mdx file contains geometry, bones, animation sequences, particle emitters, attachments, and material references.
The .blp files contain textures.
The unit object data decides which model path a hero uses.
Abilities and gameplay scripts do not need to change if only the visual model is replaced.
```

Safe experiment rule:

```text
Never edit files under raw\ directly.
Create a working copy under extracted\ or exports\ before changing anything.
```
