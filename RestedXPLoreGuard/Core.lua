-- SPDX-License-Identifier: GPL-3.0-or-later
local _, NS = ...

function NS.ValidID(id)
    return type(id) == "number" and id > 0 and id < math.huge and id == math.floor(id)
end

function NS.IsForever()
    local interface = select(4, GetBuildInfo())
    return interface == 16001 or interface == 160001
end

function NS.Enabled()
    return NS.IsForever() and NS.db and NS.db.enabled ~= false
end

function NS.Classify(id)
    if not NS.ValidID(id) then return "unknown" end
    local override = NS.db and NS.db.overrides[id]
    if override == "allow" then return "classic" end
    if override == "protect" then return "forever" end
    local ranges = NS.VanillaQuestRanges
    if type(ranges) ~= "table" or #ranges == 0 then return "unknown" end
    local low, high = 1, #ranges
    while low <= high do
        local mid = math.floor((low + high) / 2)
        local range = ranges[mid]
        if id < range[1] then high = mid - 1
        elseif id > range[2] then low = mid + 1
        else return "classic" end
    end
    return "forever"
end

local function shown(frame)
    return frame and frame:IsShown()
end

-- Match RestedXP's eventless retry precedence, including mixed NPC gossip.
function NS.VisibleEvent()
    if shown(GossipFrame) then return "GOSSIP_SHOW" end
    if shown(QuestFrameGreetingPanel) then return "QUEST_GREETING" end
    if shown(QuestFrameProgressPanel) then return "QUEST_PROGRESS" end
    if shown(QuestFrameDetailPanel) then return "QUEST_DETAIL" end
    if shown(QuestFrameRewardPanel) or shown(QuestFrameCompleteButton) then
        return "QUEST_COMPLETE"
    end
end

local function gossipBlocked()
    if not C_GossipInfo or type(C_GossipInfo.GetAvailableQuests) ~= "function"
        or type(C_GossipInfo.GetActiveQuests) ~= "function" then return true end
    -- Keep the whole NPC menu available when it contains a protected quest.
    for _, getQuests in ipairs({C_GossipInfo.GetAvailableQuests, C_GossipInfo.GetActiveQuests}) do
        local quests = getQuests()
        if type(quests) ~= "table" then return true end
        for _, quest in pairs(quests) do
            if type(quest) ~= "table" or NS.Classify(quest.questID) ~= "classic" then
                return true
            end
        end
    end
    return false
end

function NS.ShouldBlock(rxp, event, arg1, arg2, arg3)
    if not NS.Enabled() then return false end
    event = event or NS.VisibleEvent()
    if event == "GOSSIP_SHOW" then return gossipBlocked() end
    -- Legacy greetings expose titles, not reliable quest IDs. Opening a quest
    -- manually gives us its ID and restores normal Classic automation.
    if event == "QUEST_GREETING" then return true end
    local id
    if event == "QUEST_DETAIL" or event == "QUEST_PROGRESS" or event == "QUEST_COMPLETE" then
        id = GetQuestID and GetQuestID()
    elseif event == "QUEST_ACCEPT_CONFIRM" then
        -- Titles can collide with guide quests; only the event's ID is reliable.
        -- Legacy share events without an ID must remain manual.
        id = arg3
    elseif event == "QUEST_AUTOCOMPLETE" then
        id = arg1
    else
        -- Acceptance/turn-in notifications are not actions; keep guide progress.
        return false
    end
    return NS.Classify(id) ~= "classic"
end
