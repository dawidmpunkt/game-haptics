# WWHD event table (S3)

Hand-off to the effects chat: which game events exist, which need haptics.

| File | Content |
|---|---|
| `event_table.tsv` | all 897 sound ids: class, haptic (yes/maybe/no), spatial (1 world / 0 body), context (actor:function) |
| `vib_table.tsv` | the game's own rumble: 45 call sites, pattern, motor length + mask |
| `classify.py` | rules (name tokens, first match wins); rerun after editing |

Runtime: `WWHD_HAPTIC_LOG` gives id + positions → join `se_class` on id.
Review: spot checks of 60 random rows, mistakes fixed in the rules. **maybe** = your call.

| Class | Haptic | Space | Ids | Examples |
|---|---|---|---|---|
| enemy_heavy_step | yes | world | 50 | CM_BGN_T_FALL_WATER, CM_BST_HEART_BOUND, CM_CC_ENTER_GND |
| enemy_attack | yes | world | 44 | CM_BKM_ATKVINE_OUT_G2, CM_JI_ATTACK, CM_DK_FOOT_ATK_COL |
| explosion | yes | mixed | 29 | MAGMA_SR, OBJ_BOMB_DN_ST_S, CM_AM_EXPLODE |
| door_gate | yes | world | 28 | OBJ_B_SHUTTER_OPEN, OBJ_STN_DOOR_STL_BAR, OBJ_CAGE_OPEN |
| weapon_hit | yes | mixed | 27 | CM_BGN_D_HIT_PUNCH_W, LK_MS_WEP_HIT, LK_ARROW_HIT |
| break_crash | yes | world | 22 | OBJ_MINI_ICE_BREAK, OBJ_MJ_GATE_BREAK, OBJ_KOKIRI_H_CRASH |
| hookshot_grapple | yes | mixed | 21 | OBJ_PROPELLER_SPIN, LK_HS_REBOUND, OBJ_ROPE_SW_ON |
| boat | yes | mixed | 13 | SHIP_JUMP_ALIGHT, LK_SHIP_RUDDER_OUT, SHIP_WAVE_S |
| sword_swing | yes | body | 11 | LK_CUT_GRASS, LK_SUGOI_KAITEN, LK_SW_PULLOUT_S |
| bow_arrow | yes | mixed | 8 | OBJ_ICE_ARROW_AMB, LK_DRAW_BOW, CM_BST_ARROW_BOUND |
| rain_weather | yes | world | 8 | CM_BST_HAND_STRAIN, OBJ_THUNDER_FAR, ATM_RAIN_1 |
| hit_taken | yes | mixed | 6 | LK_DAMAGE_NORMAL, LK_DAMAGE_LARGE, LK_ELEC_PARALYSED |
| parry_guard | yes | mixed | 4 | LK_MGC_SHIELD_DEF, LK_MG_SHELD_USING, OBJ_LNK_SHIELD_FALL |
| ground_rumble | yes | world | 2 | ATM_JINARI, ATM_MJT_JINARI |
| land_fall | yes | body | 2 | LK_FALL_DOWN, LK_FALL_MAGMA |
| mechanism | maybe | mixed | 50 | SWITCH_PRESS, SWITCH_ACTIVE, OBJ_OSTATUE_LIGHT_SUS |
| water_sea | maybe | world | 25 | SEASHORE_NORM, ATM_MJ_WATER_PACHA, OBJ_RDUN_MAE_W_UP |
| impact_object | maybe | mixed | 20 | OBJ_BOKKURI_BOUND, OBJ_LUPY_IN_POT, OBJ_M_POT_BOUND |
| object_switch | maybe | world | 16 | OBJ_R_STAIR_APPEAR, OBJ_TOGETOGE_OUT, OBJ_HAMMER_SW_ON |
| object_impact | maybe | world | 15 | OBJ_ST_CLUB_FALL, OBJ_PT_FALL, OBJ_LNK_SWORD_FALL |
| wind | maybe | world | 14 | ATM_WIND_KINDAN, OBJ_WIND_TAG, ATM_WIND_1 |
| unclassified | maybe | world | 13 | L_FOCUS_SET, LK_HYOI_SET, LK_WTAKT_USING |
| footstep | maybe | body | 12 | FT_PW_RUN_AWAY, FT_ADD_GRASS, FT_LADDER_CLIMB_D |
| enemy_damage_die | maybe | world | 8 | CM_DK_DIE_EXPLODE, CM_BGN_M_BRK_ORB, CM_INOCHIDAMA_BREAK |
| tool_use | maybe | body | 8 | LK_ESA_THROW, LK_FAN_SWING, LK_FAN_CHUTE_CLOSE |
| fire | maybe | world | 7 | OBJ_OCHIBA_BURN, OBJ_BTD_BOARD_BURN, OBJ_TORCH_OFF |
| swim_water | maybe | body | 5 | LK_SPRINKLE_WATER, LK_SCOOP_WATER, LK_INTO_WATER |
| jump | maybe | body | 4 | LK_FT_JUMP_SHIP, LK_JUMP_FLOWER_OUT, LK_FT_JUMP |
| climb_hang | maybe | body | 3 | LK_HOFUKU, LK_FLIFT_GO_WATER, LK_SHIP_CRANE_LIFTUP |
| voice | no | mixed | 181 | CV_WZ_ATTACK, CV_RC_ENTER, CV_PW_RUN |
| enemy_other | no | world | 99 | CM_HU_RC_FLYING, CM_BKM_VINE_OUT, CM_PRAPELLO_ROLLING |
| ui_system | no | mixed | 62 | MINIGAME_WRONG, BLUE_LUPY_GET, SUBJ_VIEW_OUT |
| object_other | no | world | 45 | OBJ_TORNADE_SUS, OBJ_OTOSHIANA_SUS, OBJ_MSDAN_SUB2 |
| music_song | no | mixed | 25 | TAKT_WIND_DEMO, WTAKT_AMBIENT, WTAKT_DANCE01 |
| ambient | no | world | 10 | ATM_RIVER_S_ISLE, ATM_RIVER_S, ATM_RAKUBAN |
