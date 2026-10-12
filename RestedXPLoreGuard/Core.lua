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
    -- Mixed menus need selective processing instead of RXP's unfiltered selector.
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

local function menuQuests(event, active)
    if event == "GOSSIP_SHOW" then
        local get = C_GossipInfo and C_GossipInfo[active and "GetActiveQuests" or "GetAvailableQuests"]
        local choose = C_GossipInfo and C_GossipInfo[active and "SelectActiveQuest" or "SelectAvailableQuest"]
        if type(get) == "function" and type(choose) == "function" then
            local quests = get()
            return type(quests) == "table" and quests or {}, choose, true
        end
    elseif event == "QUEST_GREETING" then
        local count, choose
        if active then count, choose = GetNumActiveQuests, SelectActiveQuest
        else count, choose = GetNumAvailableQuests, SelectAvailableQuest end
        if type(count) ~= "function" or type(choose) ~= "function" then return {} end
        local quests = {}
        for i = 1, count() do
            local id, complete
            if active then
                if GetActiveQuestID then id = GetActiveQuestID(i) end
                if GetActiveTitle then complete = select(2, GetActiveTitle(i)) end
            elseif GetAvailableQuestInfo then
                id = select(5, GetAvailableQuestInfo(i))
            end
            quests[i] = {questID=id, isComplete=complete}
        end
        return quests, choose, false
    end
    return {}
end

function NS.SelectClassicQuest(rxp, event)
    if event ~= "GOSSIP_SHOW" and event ~= "QUEST_GREETING" then return end
    local profile = rxp.settings and rxp.settings.profile
    if not profile or not profile.enableQuestAutomation or rxp.isHidden
        or (IsControlKeyDown and IsControlKeyDown()) then return end
    -- Turn-ins retain priority over acceptance, as in RestedXP. Every candidate
    -- is checked by its actual NPC-menu ID, never by title or a stale open ID.
    for _, active in ipairs({true, false}) do
        local quests, choose, byID = menuQuests(event, active)
        for index, quest in ipairs(quests) do
            if type(quest) == "table" and NS.Classify(quest.questID) == "classic"
                and not (rxp.disabledQuests and rxp.disabledQuests[quest.questID]) then
                local eligible
                if active and quest.isComplete and type(rxp.GetStepQuestReward) == "function" then
                    eligible = select(2, rxp.GetStepQuestReward(quest.questID))
                elseif not active and type(rxp.QuestAutoAccept) == "function" then
                    eligible = rxp.QuestAutoAccept(quest.questID)
                end
                if eligible then
                    choose(byID and quest.questID or index)
                    return
                end
            end
        end
    end
end

function NS.ShouldBlock(rxp, event, arg1, arg2, arg3)
    if not NS.Enabled() then return false end
    event = event or NS.VisibleEvent()
    if event == "GOSSIP_SHOW" then return gossipBlocked() end
    -- RXP's title-based greeting selection is replaced with ID-based selection.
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
