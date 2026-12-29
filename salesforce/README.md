# Salesforce part

Salesforce keeps the deal once the creator has approved the reply: the terms, usage rights, deliverables and payments. The AI work stays in Python. Salesforce calls the web API.

**What has been tested:** the approval screen has 5 passing tests. The Apex code and the objects pass an offline type check. **Nothing has been deployed to a Salesforce org yet**, so the 5 Apex tests, the reminder flow and the Agentforce action have not run.

| Part | What it does |
|---|---|
| `objects/` | Brand Deal, and under it Contract Term, Usage Right, Deliverable and Deal Payment |
| `lwc/dealReview` | The approval screen: risks with quotes, the draft, and approve, new draft or stop |
| `classes/ReviewClient` | Calls the web API |
| `classes/DealReviewController` | Copies the result into Salesforce. Terms and the reply are saved only after an approval |
| `classes/WhoCanUseMyContent` | Answers "Which brands can still use my photos in March?" for Agentforce or a Flow |
| `flows/Deal_Payment_Reminder` | Each morning, makes a task for unpaid payments due in three days |

## Try it in your own org

You need a free [Developer Edition](https://developer.salesforce.com/signup) org, Node.js, and the web API running at a public `https://` address. Salesforce cannot reach `localhost`.

1. Install the tool and sign in. A browser window opens.
   ```
   npm install --global @salesforce/cli
   cd salesforce
   sf org login web --alias clauseai --set-default
   ```
2. Store the API's address and key. The key stays in Salesforce and never goes into this repository.
   - Setup, **Named Credentials**, tab **External Credentials**, New. Label and name `ClauseAI`, protocol **Custom**.
   - In it, add a principal called `Main` with a parameter `ApiKey` set to your `API_KEY` value.
   - Add a custom header: name `X-API-Key`, value `{!$Credential.ClauseAI.ApiKey}`. Tick **Allow Formulas in HTTP Header** in the next step.
   - Tab **Named Credentials**, New. Label and name `ClauseAI`, the URL of the API, and the external credential from above. Untick **Generate Authorization Header**.
3. Send the project to the org and run its tests.
   ```
   sf project deploy start --test-level RunLocalTests
   sf org assign permset --name ClauseAI_User
   ```
4. Setup, **Permission Sets**, ClauseAI User, **External Credential Principal Access**: add `ClauseAI - Main`.
5. Open a Brand Deal, choose **Edit Page**, and drag **Deal Review** onto it. Save and activate.
6. Create a deal with a brand, a creator and contract sample `01`, then press **Start review**.
7. Setup, **Flows**, Deal Payment Reminder: read it, change the start date and time, and activate it. It arrives switched off.

## The Agentforce action

If your org has Agentforce: open the agent in **Agentforce Builder**, add an action, choose **Apex** and pick **Find Brands That Can Use My Content**. Tell the agent to answer usage questions only with this action. Then ask "Which brands can use my photos in March 2027?".

Without Agentforce, the same action works for free: make a **Screen Flow** with two date fields, add the action, and show its answer on the next screen.

Usage rights are typed in by a person from the signed contract. The review does not fill them in, because a signed contract can differ from the one that was reviewed.
