# v7 design: roaming bhootni, mysterious Aunt Alka, real foley

Goal: she feels alive and unpredictable, the aunt becomes a mystery you piece together, and every physical action has a real sound.

## 1. The bhootni (Watcher) roams the house

She is always *somewhere*. She has a real position on a waypoint graph through the foyer, hall, back room, upstairs (unwalkable; she is only heard there) and, outside, the garden and tree line. She moves between rooms on her own.

- **She is audible.** Bare-foot steps, floor creaks and breathing play at her real position (3D panned), so the player can track her by ear.
- **Footsteps above** follow her when she is upstairs.

### AI director (tension, not a fixed timer)
- Tension rises with time and with puzzle activity, and drops after an encounter.
- Encounters fire at random within windows of about 25–70 s, more often while a puzzle is open. The user asked for this explicitly.
- The same encounter type never comes twice in a row.
- About 1 in 3 beats is a fake-out with no ghost (a creak, a door drifting, lights flickering, a knock), so she can't be predicted.

### Encounter types
| Type | What happens | Can it hurt you? |
|---|---|---|
| Glimpse | She crosses a doorway or the end of the hall at the edge of your view and is gone when you turn | No |
| Look-away | You turn back and she is standing in the room; look away and back, and she is gone, or closer | No; a 3rd approach becomes a Hunt |
| Behind you | Steps and a breath behind you; turn and nothing is there, or her face for 2 frames | No |
| Reflection | She appears in window glass, the photo's glass or a dark TV/radio face, standing behind you | No |
| Peek | Her head leans out from a doorframe or the stair rail, then pulls back | No |
| Hunt | The existing close-your-eyes presence, now started by her walking in from where she really was | Yes: the 3 lives |
| Outside | Pale figure between the trees near the gate; in the car's rear window during the drive | No |

**Fairness:**
- Only a Hunt costs a life, and every Hunt is telegraphed (sound and the eye button).
- Hunts cool down after you are caught.
- When the Jumpscares setting is off, all of this is respected.
- She never appears inside geometry; reuse the room bounds and line-of-sight checks from v6.

## 2. Aunt Alka: present, but never seen

Is Alka alive? Was the voice behind the door her, or *her* wearing Alka's voice? The game never says outright.

**Traces of Alka**
- A cup of chai still steaming on the foyer table.
- Her shawl over a chair: look away and it's gone; later it's on the stair rail.
- Her rocking chair still rocking.
- Wet chappals by the door.
- A shadow passing behind frosted upstairs glass.
- Humming the radio lullaby from a room you can't reach.
- The landline ringing when no one is calling.

**Alka's letters:** 3 collectible pages, one near each puzzle, read aloud by Alka.
1. Every year she has written to the family; the dates run from 1938 to 2016 in the same handwriting.
2. "I keep her company, so she doesn't go looking."
3. "If you're reading this, I couldn't keep her waiting. Don't let her see you in the glass."

**Endings tie-in**
- The mirror reveal stays.
- Picking up all 3 letters changes the last line of the end card (hidden ending text).
- Game over keeps "She found you."

## 3. Real foley everywhere

Real recorded or high-quality sounds, all CC0 or royalty-free and credited:
- **Front door:** 3 knuckle knocks on old wood, with a handle rattle.
- **Player footsteps by surface:** road, gravel, wet grass or mud, stone path, wooden veranda, tiled or wooden floor inside.
- **Car:** car doors, engine stop, wipers, rain on the roof.
- **Gate:** chain rattle, padlock unlock, gate creak.
- **Post box:** metal lid.
- **Objects:** key jingle on pickup; the photo frame picked up and set down; the radio knob and power click; ledger page turns; wooden lock wheels; back-room door handle and creak; cloth pulled from the mirror.
- **House:** window rattle, thunder variants, wind gusts.
- **Characters:** Dad's footsteps; the bhootni's bare feet and her knocks from inside walls.
